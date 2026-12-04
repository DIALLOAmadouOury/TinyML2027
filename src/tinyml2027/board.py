"""TP03 — dialoguer avec le firmware infer_nano, garder chaque essai en journal et le résumer.

  uv run python -m tinyml2027.board replay [--port PORT]
  uv run python -m tinyml2027.board live --continuous [--port PORT]
  uv run python -m tinyml2027.board live --gesture periodic [--seconds 20] [--port PORT]
  uv run python -m tinyml2027.board summary results/tp03/live-*.txt

replay  envoie R : la carte affiche son en-tête (firmware, SHA-256 du modèle, arena), puis rejoue
        les golden vectors de golden.h. Le SHA-256 est comparé à celui du modèle produit par
        quantize_motion (artifacts/motion/release_manifest.json). Code de sortie 0 seulement si
        le rejeu est OK et si le modèle est le bon.
live    envoie L, affiche les lignes LIVE à la réception, renvoie L et les résume : classes,
        scores, temps de calcul. --gesture est le geste que vous effectuez ; la carte l'ignore,
        il sert seulement à étiqueter le journal et à compter les bonnes réponses.
summary relit des journaux live enregistrés (sans carte) et affiche une ligne par journal.

Chaque essai est enregistré dans results/tp03/ avec les lignes exactes envoyées par la carte.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .capture import CaptureError, open_port, pick_port
from .train_motion import LABELS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/tp03"
MANIFEST = ROOT / "artifacts/motion/release_manifest.json"

LIVE_RE = re.compile(
    r"^LIVE (?P<label>\w+)(?P<uncertain> \(incertain\))?"
    r" stationary=(?P<p_stationary>[\d.]+) periodic=(?P<p_periodic>[\d.]+) impact=(?P<p_impact>[\d.]+)"
    r" \| rms=(?P<rms>[\d.]+) crest=(?P<crest>[\d.]+) dom=(?P<dom>[\d.]+)Hz fs=(?P<fs>[\d.]+)"
    r" feat_us=(?P<feat_us>\d+) invoke_us=(?P<invoke_us>\d+)")


# ------------------------------------------------------------------ lecture des journaux (sans carte)

def parse_header(lines: list[str]) -> dict:
    """Couples clé=valeur des lignes « # », et lignes ERREUR."""
    info = {}
    for line in lines:
        if line.startswith("#"):
            info.update(re.findall(r"(\w+)=(.+?)(?= \w+=|$)", line))
        elif line.startswith("ERREUR"):
            info.setdefault("errors", []).append(line)
    return info


def parse_replay(lines: list[str]) -> tuple[pd.DataFrame, dict]:
    """Le tableau du rejeu (une ligne par fenêtre témoin) et son résumé."""
    cols, rows, summary = None, [], {}
    for line in lines:
        if line.startswith("nom,"):
            cols = line.split(",")
        elif cols and line.count(",") == len(cols) - 1 and not line.startswith(("#", "REPLAY", "LIVE")):
            rows.append(line.split(","))
        elif line.startswith("REPLAY RESUME"):
            summary.update({k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", line)})
        elif line.startswith("REPLAY STATUT"):
            summary["statut"] = line.split()[-1]
    table = pd.DataFrame(rows, columns=cols) if cols else pd.DataFrame()
    for c in ("rms", "crest", "dominant_hz", "band_power"):
        if c in table:
            table[c] = table[c].astype(float)
    for c in ("feat_us", "invoke_us"):
        if c in table:
            table[c] = table[c].astype(int)
    for c in ("xq", "yq"):
        if c in table:
            table[c + "_lsb"] = table[c].str.replace("lsb", "").astype(int)
    return table, summary


def parse_live(lines: list[str]) -> pd.DataFrame:
    """Une ligne par classification LIVE."""
    rows = []
    for line in lines:
        m = LIVE_RE.match(line)
        if m:
            d = m.groupdict()
            rows.append({"classe": d["label"], "incertain": bool(d["uncertain"]),
                         **{k: float(d[k]) for k in ("p_stationary", "p_periodic", "p_impact", "rms", "crest", "dom", "fs")},
                         "feat_us": int(d["feat_us"]), "invoke_us": int(d["invoke_us"])})
    return pd.DataFrame(rows)


def live_summary(df: pd.DataFrame, gesture: str | None) -> dict:
    if df.empty:
        return {"n": 0}
    s = {"n": int(len(df)), "counts": {l: int((df.classe == l).sum()) for l in LABELS},
         "incertain": int(df.incertain.sum()),
         "meilleur_score_moyen": float(df[[f"p_{l}" for l in LABELS]].max(axis=1).mean()),
         "feat_us": [int(df.feat_us.min()), int(df.feat_us.max())],
         "invoke_us": [int(df.invoke_us.min()), int(df.invoke_us.max())],
         "fs_hz_moyen": float(df.fs.mean())}
    if gesture:
        s["geste"] = gesture
        s["corrects"] = int((df.classe == gesture).sum())
    return s


def read_log(path: Path) -> tuple[pd.DataFrame, str | None]:
    """Un journal live enregistré : ses classifications et le geste noté en première ligne."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    m = re.search(r"\b(?:geste|consigne)=(\w+)", lines[0]) if lines else None
    gesture = m.group(1) if m and m.group(1) in LABELS else None
    return parse_live(lines), gesture


def summary_line(s: dict) -> str:
    return (f"{s['n']} fenêtres : " + ", ".join(f"{k} {v}" for k, v in s["counts"].items())
            + (f" ; {s['corrects']}/{s['n']} {s['geste']}" if "geste" in s else "")
            + f" ; incertaines {s['incertain']} ; meilleur score moyen {s['meilleur_score_moyen']:.2f}")


def check_model(header: dict, manifest: Path = MANIFEST) -> dict:
    """La carte exécute-t-elle le modèle produit par quantize_motion ?"""
    expected = json.loads(manifest.read_text(encoding="utf-8"))["model_int8_sha256"] if manifest.exists() else None
    return {"carte_sha256": header.get("model_sha256"), "attendu_sha256": expected,
            "meme_modele": expected is not None and header.get("model_sha256") == expected}


def plot_live(logs: list[Path], out: Path | None = None, show: bool = False):
    """Scores et RMS de chaque fenêtre classée en direct, un panneau par journal."""
    import matplotlib.pyplot as plt

    logs = [Path(p) for p in logs]
    fig, axes = plt.subplots(2, len(logs), figsize=(4.2 * len(logs), 5.2), squeeze=False, sharey="row")
    colors = {"stationary": "#66c2a5", "periodic": "#fc8d62", "impact": "#8da0cb"}
    for k, log in enumerate(logs):
        df, gesture = read_log(log)
        a, b = axes[0, k], axes[1, k]
        for l in LABELS:
            a.plot(df.index, df[f"p_{l}"], "o-", ms=3, color=colors[l], label=l)
        a.axhline(0.6, color="grey", ls=":", lw=1)
        ok = int((df.classe == gesture).sum()) if gesture else None
        a.set_title(f"geste : {gesture or '?'}" + (f"  ({ok}/{len(df)} corrects)" if gesture else ""), fontsize=10)
        b.semilogy(df.index, df.rms, "k.-")
        b.set_xlabel("fenêtre (une toutes les ≈ 1,1 s)")
    axes[0, 0].set_ylabel("score")
    axes[1, 0].set_ylabel("rms (g)")
    axes[0, -1].legend(fontsize=8)
    fig.suptitle("MESURE — classification en direct sur la Nano (pointillé : seuil d'incertitude 0,6)", fontsize=10)
    fig.tight_layout()
    if out is not None:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=150)
    if show:
        plt.show()
    else:
        plt.close(fig)
    return fig


# ------------------------------------------------------------------ carte

def _read_until(
    ser, stop: Callable[[str], bool], timeout_s: float | None, *,
    lines: list[str] | None = None, on_line: Callable[[str], None] | None = None,
) -> list[str]:
    if lines is None:
        lines = []
    t0 = time.monotonic()
    while timeout_s is None or time.monotonic() - t0 < timeout_s:
        raw = ser.readline()
        if not raw:
            continue
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        lines.append(line)
        if on_line is not None:
            on_line(line)
        if stop(line):
            break
    return lines


def _save(kind: str, lines: list[str], out: Path, extra: str = "") -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{kind}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.txt"
    head = f"# hote_utc={datetime.now(timezone.utc).isoformat(timespec='seconds')} {extra}".rstrip()
    path.write_text("\n".join([head, *lines]) + "\n", encoding="utf-8", newline="\n")
    return path


def _wait_quiet(ser, silence_s: float = 1.0, max_s: float = 8.0) -> None:
    """Juste après un téléversement, la carte redémarre et affiche son en-tête puis un rejeu.
    On laisse passer ce flot (jusqu'à `silence_s` sans aucune ligne) avant d'envoyer une commande,
    sinon la réponse lue serait celle du démarrage, sans son en-tête."""
    t0 = last = time.monotonic()
    while time.monotonic() - t0 < max_s and time.monotonic() - last < silence_s:
        if ser.readline():
            last = time.monotonic()
    ser.reset_input_buffer()


def replay(port: str, out: Path = OUT, timeout_s: float = 15.0) -> tuple[list[str], Path]:
    ser = open_port(port)
    try:
        _wait_quiet(ser)
        ser.write(b"R")
        lines = _read_until(ser, lambda l: l.startswith("REPLAY STATUT") or l.startswith("ERREUR init"), timeout_s)
    finally:
        ser.close()
    return lines, _save("replay", lines, out)


def live(
    port: str, seconds: float | None, gesture: str | None, out: Path = OUT,
    *, on_line: Callable[[str], None] | None = None,
) -> tuple[list[str], Path]:
    ser = open_port(port)
    try:
        _wait_quiet(ser)
        ser.write(b"L")
        def live_status(line: str) -> bool:
            return line.startswith(("LIVE debut", "LIVE fin", "ERREUR"))

        lines = _read_until(ser, live_status, 3.0)
        if lines and lines[-1].startswith("LIVE fin"):
            # Une session précédente a laissé le mode live actif.
            ser.write(b"L")
            lines = _read_until(ser, live_status, 3.0)
        if not lines or not lines[-1].startswith("LIVE debut"):
            raise CaptureError("la carte n'a pas démarré le mode live : " + " | ".join(lines[-3:]))
        try:
            if on_line is not None:
                on_line(lines[-1])
            _read_until(ser, lambda l: False, seconds, lines=lines, on_line=on_line)
        except KeyboardInterrupt:
            pass
        finally:
            ser.write(b"L")
            _read_until(ser, lambda l: l.startswith("LIVE fin"), 3.0, lines=lines, on_line=on_line)
    finally:
        ser.close()
    duration = "continu" if seconds is None else f"{seconds:g}"
    return lines, _save(f"live-{gesture or 'sans-etiquette'}", lines, out, f"geste={gesture} secondes={duration}")


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def report_replay(lines: list[str], path: Path) -> int:
    """Affiche le rejeu et renvoie 0 seulement si 8/8 et même modèle."""
    header, (table, summary) = parse_header(lines), parse_replay(lines)
    model = check_model(header)
    print(f"carte : {header.get('firmware')} {header.get('board_revision')} {header.get('imu')}, "
          f"modèle {header.get('model_version')} {header.get('model_bytes')} octets, "
          f"arena {header.get('arena_used')}/{header.get('arena_size')} octets")
    for e in header.get("errors", []):
        print(e)
    if not table.empty:
        print(table[["nom", "features", "xq", "yq", "classe", "attendu", "feat_us", "invoke_us", "statut"]]
              .to_string(index=False))
    print(f"rejeu : {summary.get('ok', 0)}/{summary.get('n', 0)} OK, statut {summary.get('statut', 'absent')}")
    print(f"SHA-256 du modèle sur la carte {str(model['carte_sha256'])[:16]}…, quantize_motion "
          f"{str(model['attendu_sha256'])[:16]}… : {'même modèle' if model['meme_modele'] else 'MODÈLE DIFFÉRENT'}")
    print(f"journal : {_rel(path)}")
    return 0 if summary.get("statut") == "OK" and model["meme_modele"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tinyml2027.board", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("replay", help="rejouer les golden vectors sur la carte")
    l = sub.add_parser("live", help="afficher les prédictions en direct")
    l.add_argument("--gesture", choices=LABELS, help="le geste que vous effectuez pendant l'essai")
    duration = l.add_mutually_exclusive_group()
    duration.add_argument("--seconds", type=float, default=20.0, help="durée de l'essai (par défaut : 20 s)")
    duration.add_argument("--continuous", action="store_true", help="continuer jusqu'à Ctrl+C")
    sm = sub.add_parser("summary", help="résumer des journaux live enregistrés (sans carte)")
    sm.add_argument("logs", nargs="+", type=Path)
    for p in (r, l):
        p.add_argument("--port", help="port série (défaut : la seule carte Arduino connectée)")
        p.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        for log in a.logs:
            df, gesture = read_log(log)
            s = live_summary(df, gesture)
            print(f"{log.name} : " + (summary_line(s) if s["n"] else "aucune classification LIVE"))
        return 0
    try:
        port = pick_port(a.port)[0]
        if a.cmd == "replay":
            return report_replay(*replay(port, a.out))
        lines, path = live(port, None if a.continuous else a.seconds, a.gesture, a.out,
                           on_line=lambda line: print(line, flush=True))
        s = live_summary(parse_live(lines), a.gesture)
        if not s["n"]:
            print("aucune classification LIVE reçue")
            print(f"journal : {_rel(path)}")
            return 1
        print(summary_line(s))
        print(f"caractéristiques {s['feat_us'][0]}-{s['feat_us'][1]} µs, inférence {s['invoke_us'][0]}-{s['invoke_us'][1]} µs, "
              f"fs {s['fs_hz_moyen']:.1f} Hz")
        print(f"journal : {_rel(path)}")
        return 0
    except CaptureError as e:
        print(f"ERREUR : {e}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
