"""TP01 — tracer un enregistrement et ses caractéristiques.

  uv run python -m tinyml2027.plot_tp01 signal s01_periodic_t01 [--data data] [--show]
  uv run python -m tinyml2027.plot_tp01 signal chemin/vers/essai.csv
  uv run python -m tinyml2027.plot_tp01 features [--table results/tp01/features.csv] [--show]

`signal` trace les trois axes d'un enregistrement en fonction du temps, repère les
fenêtres de 256 mesures (vertes si valides, rouges sinon) et trace les quatre
caractéristiques calculées sur chaque fenêtre de l'axe x.

`features` lit la table produite par `build_features` et trace, pour les fenêtres
valides, la distribution de chaque caractéristique par geste et deux nuages de points.

Les images sont écrites dans results/tp01/figures/. Avec --show, elles s'ouvrent
aussi dans une fenêtre. Rien n'est corrigé ni interpolé : une lacune reste visible.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

from . import dataset, features as F, recording

CONDITIONS = ["stationary", "periodic", "impact"]
COLORS = {"stationary": "#4c72b0", "periodic": "#dd8452", "impact": "#55a868"}
UNITS = {"rms_g": "g", "crest_factor": "sans unité", "dominant_hz": "Hz", "band_power_g2": "g²"}


def _plt(show: bool):
    # Hors Jupyter et sans --show : backend sans fenêtre (fonctionne sans écran).
    if not show and "ipykernel" not in sys.modules:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 110, "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False})
    return plt


def resolve_recording(name: str, data_root: Path) -> Path:
    """Accepte un chemin de CSV ou un identifiant d'essai (ex. s01_periodic_t01)."""
    p = Path(name)
    if p.suffix == ".csv":
        if not p.exists():
            raise SystemExit(f"fichier introuvable : {p}")
        return p
    for accepted in (True, False):
        session = name.split("_")[0]
        path = dataset.recording_path(data_root, session, name, accepted)
        if path.exists():
            return path
    raise SystemExit(f"enregistrement {name} introuvable dans {data_root}/raw ni {data_root}/rejected. "
                     f"Sans carte, ajoutez --data datasets/motion-nano-v1.")


def source_tag(csv_path: Path) -> str:
    """Nature des données, lue dans le .json écrit à l'acquisition à côté du CSV."""
    meta = csv_path.with_suffix(".json")
    if not meta.exists():
        return "SOURCE INCONNUE (pas de .json)"
    src = json.loads(meta.read_text(encoding="utf-8")).get("source", "")
    return {"hardware": "MESURE", "simulated": "SIMULATION"}.get(src, f"SOURCE {src or 'INCONNUE'}")


def plot_signal(path: Path, out_dir: Path, show: bool) -> Path:
    plt = _plt(show)
    df = recording.read_csv(path)
    qc = recording.quality(df)
    f = F.extract(df)
    t_s = df["t_us"].to_numpy(np.float64) * 1e-6
    t0 = t_s[0]

    fig, axes = plt.subplots(8, 1, figsize=(10, 12), sharex=True,
                             gridspec_kw={"height_ratios": [1.3, 1.3, 1.3, 0.6, 1, 1, 1, 1]})
    # Un panneau par axe : la pesanteur (~1 g sur z) écraserait sinon les petites variations de x.
    for ax, col, c in zip(axes[:3], ("ax_g", "ay_g", "az_g"), ("#c2410c", "#2563eb", "#6b7280")):
        ax.plot(t_s - t0, df[col], lw=0.8, color=c)
        ax.set_ylabel(f"{col}\n(g)", fontsize=8)
    axes[0].text(0.01, 0.9, "axe utilisé pour les caractéristiques", transform=axes[0].transAxes,
                 fontsize=8, color="#c2410c", va="top")
    verdict = "VALIDE" if qc.valid else "INVALIDE : " + ", ".join(qc.reasons)
    axes[0].set_title(f"{source_tag(path)} — {path.name} — {qc.n_samples} mesures, {qc.measured_fs_hz:.1f} Hz, "
                 f"{qc.n_gaps} lacune(s) — {verdict}")

    # Bande des fenêtres : une barre par fenêtre, alternée sur deux lignes pour voir le chevauchement.
    ax = axes[3]
    for i, r in f.iterrows():
        a, b = t_s[r.start] - t0, t_s[r.end - 1] - t0
        ax.barh(i % 2, b - a, left=a, height=0.8, color="#16a34a" if r.valid else "#dc2626", alpha=0.6)
    ax.set_yticks([])
    ax.set_ylabel("fenêtres", rotation=0, ha="right", va="center")

    # Caractéristiques au centre de chaque fenêtre. Les fenêtres invalides valent NaN :
    # la courbe est interrompue au lieu de relier les points par-dessus le défaut.
    v = f[f.valid]
    centers = np.array([(t_s[s] + t_s[e - 1]) / 2 - t0 for s, e in zip(f.start, f.end)])
    for ax, name in zip(axes[4:], F.FEATURES):
        if len(v):
            ax.plot(centers, f[name], "o-", ms=3, lw=1, color="#111827")
        ax.set_ylabel(f"{name}\n({UNITS[name]})", fontsize=8)
    axes[-1].set_xlabel("temps depuis la première mesure (s)")
    if not len(v):
        axes[4].text(0.5, 0.5, "aucune fenêtre valide", transform=axes[4].transAxes, ha="center")

    fig.tight_layout()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"signal_{path.stem}.png"
    fig.savefig(out, bbox_inches="tight")
    print(f"{len(f)} fenêtres, {len(v)} valides -> {out}")
    if show:
        plt.show()
    plt.close(fig)
    return out


def plot_features(table_path: Path, out_dir: Path, show: bool) -> list[Path]:
    plt = _plt(show)
    if not table_path.exists():
        raise SystemExit(f"{table_path} introuvable : lancez d'abord `python -m tinyml2027.build_features`.")
    table = pd.read_csv(table_path)
    v = table[table["valid"].astype(str) == "True"]
    if v.empty:
        raise SystemExit(f"aucune fenêtre valide dans {table_path}")
    conds = [c for c in CONDITIONS if c in set(v.condition)] + sorted(set(v.condition) - set(CONDITIONS))
    simulated = (table["source"] == "simulated").any()
    tag = "SIMULATION" if simulated else "MESURE"
    out_dir.mkdir(parents=True, exist_ok=True)
    outs = []

    # 1. Distribution de chaque caractéristique par geste.
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.6))
    for ax, name in zip(axes, F.FEATURES):
        data = [v.loc[v.condition == c, name].to_numpy() for c in conds]
        bp = ax.boxplot(data, patch_artist=True, showfliers=True, flierprops={"markersize": 2})
        for patch, c in zip(bp["boxes"], conds):
            patch.set_facecolor(COLORS.get(c, "#9ca3af"))
            patch.set_alpha(0.7)
        ax.set_xticks(range(1, len(conds) + 1), conds, rotation=20)
        ax.set_title(f"{name} ({UNITS[name]})")
        if name in ("rms_g", "band_power_g2"):
            ax.set_yscale("log")
    fig.suptitle(f"{tag} — distribution des caractéristiques par geste ({len(v)} fenêtres valides)")
    fig.tight_layout()
    outs.append(out_dir / "features_boites.png")
    fig.savefig(outs[-1], bbox_inches="tight")

    # 2. Deux nuages de points : amplitude et rythme.
    fig2, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    markers = "osD^vP*X"
    sessions = sorted(v.session_id.unique())
    pairs = (("rms_g", "crest_factor"), ("dominant_hz", "band_power_g2"))
    for ax, (fx, fy) in zip(axes, pairs):
        for c in conds:
            for k, s in enumerate(sessions):
                d = v[(v.condition == c) & (v.session_id == s)]
                ax.scatter(d[fx], d[fy], s=14, alpha=0.75, color=COLORS.get(c, "#9ca3af"),
                           marker=markers[k % len(markers)], edgecolors="none")
        ax.set_xlabel(f"{fx} ({UNITS[fx]})")
        ax.set_ylabel(f"{fy} ({UNITS[fy]})")
        if fx == "rms_g":
            ax.set_xscale("log")
        if fy == "band_power_g2":
            ax.set_yscale("log")
    handles = [plt.Line2D([], [], ls="", marker="o", color=COLORS.get(c, "#9ca3af"), label=c) for c in conds]
    handles += [plt.Line2D([], [], ls="", marker=markers[k % len(markers)], color="#374151", label=s)
                for k, s in enumerate(sessions)]
    axes[1].legend(handles=handles, fontsize=7, loc="best")
    fig2.suptitle(f"{tag} — couleur : geste ; forme : session")
    fig2.tight_layout()
    outs.append(out_dir / "features_nuages.png")
    fig2.savefig(outs[-1], bbox_inches="tight")

    for o in outs:
        print(f"-> {o}")
    if simulated:
        print("Attention : la table contient des données SIMULÉES.")
    if show:
        plt.show()
    plt.close("all")
    return outs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("signal", help="tracer un enregistrement, ses fenêtres et ses caractéristiques")
    s.add_argument("recording", help="identifiant (ex. s01_periodic_t01) ou chemin d'un CSV")
    s.add_argument("--data", default="data", type=Path, help="racine du dataset (défaut : data)")
    ft = sub.add_parser("features", help="tracer la table des caractéristiques")
    ft.add_argument("--table", default="results/tp01/features.csv", type=Path)
    for p in (s, ft):
        p.add_argument("--out", default="results/tp01/figures", type=Path)
        p.add_argument("--show", action="store_true", help="ouvrir aussi les figures dans une fenêtre")
    args = ap.parse_args(argv)
    if args.cmd == "signal":
        plot_signal(resolve_recording(args.recording, args.data), args.out, args.show)
    else:
        plot_features(args.table, args.out, args.show)
    return 0


if __name__ == "__main__":
    sys.exit(main())
