"""TP03 — quantification INT8, comparaison FP32/INT8, golden vectors et en-têtes du firmware.

  uv run python -m tinyml2027.quantize_motion [--artifacts artifacts/motion] [--data data]
                                              [--firmware DOSSIER | --no-headers]

Entrées : artefacts du TP02 (model.keras, calibration_train.npy, preprocessing.json,
labels.json, training_config.json) et les enregistrements bruts (pour les golden vectors).

Sorties :
  artifacts/motion/model_int8.tflite, comparison.json, golden_vectors.npz, release_manifest.json
  labs/03-embedded-inference/firmware/infer_nano/{model_data.h, model_params.h, golden.h}
  (un autre dossier avec --firmware, aucun avec --no-headers)

Golden vectors = fenêtres BRUTES (ax_g, t_us) de la session de test, plus deux cas
limites synthétiques (fenêtre constante, sinusoïde pure). Pour chacune : features
Python (float64), entrées standardisées, codes int8 d'entrée, codes int8 de sortie
et scores attendus selon LiteRT desktop. Le firmware les rejoue AVANT le mode live.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import dataset, features as F, recording, tflite_tools as tt
from .train_motion import LABELS, Scaler, transform

ROOT = Path(__file__).resolve().parents[2]
FIRMWARE = ROOT / "labs/03-embedded-inference/firmware/infer_nano"

# Tolérances de parité Python (float64) / Nano (float32), déclarées AVANT la mesure sur carte.
TOL = {"rel_feature": 1e-4, "dominant_bins": 1, "input_lsb": 1, "output_lsb": 2}


def _cf(v: float) -> str:
    t = f"{float(v):.9g}"
    if not any(c in t for c in ".en"):
        t += ".0"
    return t + "f"


def golden_windows(data_root: Path, test_session: str, per_class: int = 2) -> list[dict]:
    rows = [r for r in dataset.read_manifest(data_root) if r["session_id"] == test_session and r["valid"] == "1"]
    missing = sorted(set(LABELS) - {r["condition"] for r in rows})
    if missing:
        # Sans cet arrêt, golden.h ne contiendrait que les 2 vecteurs synthétiques (rejeu « 2/2 » au lieu de 8/8).
        raise SystemExit(f"aucun enregistrement valide de la session {test_session} pour {', '.join(missing)} "
                         f"dans {data_root} : indiquez le dataset utilisé au TP01/TP02, par exemple "
                         f"--data datasets/motion-nano-v1")
    out = []
    for r in sorted(rows, key=lambda r: LABELS.index(r["condition"])):
        df = recording.read_csv(dataset.recording_path(data_root, r["session_id"], r["recording_id"], True))
        valid = [(s, e) for s, e, ok, _ in F.windows(df) if ok]
        picks = [valid[0], valid[len(valid) // 2]][:per_class]
        for s, e in picks:
            w = df.iloc[s:e]
            out.append({"name": f"{r['recording_id']}@{s}", "label": r["condition"],
                        "ax": w.ax_g.to_numpy(np.float64), "t_us": (w.t_us - w.t_us.iloc[0]).to_numpy(np.int64)})
    t = (np.arange(F.N) * 8600).astype(np.int64)
    out.append({"name": "synthetique_constante", "label": "stationary", "ax": np.full(F.N, 0.01), "t_us": t})
    fs = (F.N - 1) / (t[-1] * 1e-6)
    out.append({"name": "synthetique_sinus_2hz", "label": "periodic",
                "ax": 0.1 * np.sin(2 * np.pi * 2.0 * np.arange(F.N) / fs), "t_us": t})
    return out


def load(A: Path) -> dict:
    """Les artefacts du TP02 dont part le TP03."""
    import keras

    prep = json.loads((A / "preprocessing.json").read_text(encoding="utf-8"))
    return {
        "model": keras.models.load_model(A / "model.keras"),
        "prep": prep,
        "cfg": json.loads((A / "training_config.json").read_text(encoding="utf-8")),
        "scaler": Scaler(np.array(prep["standardize"]["mean"]), np.array(prep["standardize"]["std"])),
        "calib": np.load(A / "calibration_train.npy"),
        "flat32": (A / "model_fp32.tflite").read_bytes(),
    }


def fp32_tflite(model) -> bytes:
    """Le même réseau converti en .tflite float32, sans quantification."""
    import tensorflow as tf

    with tt.quiet():
        return tf.lite.TFLiteConverter.from_keras_model(model).convert()


def convert(model, calib) -> tuple[bytes, tt.ModelReport]:
    """INT8 complet, calibré sur les entrées d'entraînement, puis contrôlé contre le firmware."""
    flat8 = tt.convert_int8(model, calib)
    rep8 = tt.inspect(flat8)
    tt.check_tflm_compatible(rep8)
    tt.check_int8(rep8)
    return flat8, rep8


def test_windows(cfg: dict, scaler) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Les fenêtres de test du TP02 : (table, entrées standardisées X, classes y)."""
    path = Path(cfg["features_file"])
    feats = pd.read_csv(path if path.is_absolute() else ROOT / path)
    feats = feats[feats.valid & (feats.session_id == cfg["test_session"])]
    return feats, scaler(transform(feats)).astype(np.float32), feats.condition.map(LABELS.index).to_numpy()


def compare(flat32: bytes, flat8: bytes, feats: pd.DataFrame, X, y, test_session: str):
    """FP32 et INT8 sur les MÊMES fenêtres de test. Renvoie (comparaison, p32, p8)."""
    qi = tt.inspect(flat8).inputs[0]
    p32 = tt.run(flat32, X)["y"]
    p8 = tt.run(flat8, X)["y"]
    xq = tt.quantize(X, qi.scale, qi.zero_point)
    comp = {
        "n_windows": int(len(X)), "test_session": test_session,
        "size_bytes": {"fp32": len(flat32), "int8": len(flat8)},
        "accuracy": {"fp32": float((p32.argmax(1) == y).mean()), "int8": float((p8.argmax(1) == y).mean())},
        "agreement_fp32_int8": float((p32.argmax(1) == p8.argmax(1)).mean()),
        "max_abs_score_diff": float(np.abs(p32 - p8).max()),
        "disagreements": [
            {"window": f"{r.recording_id}@{r.start}", "fp32": p32[i].round(4).tolist(), "int8": p8[i].round(4).tolist()}
            for i, r in enumerate(feats.itertuples()) if p32[i].argmax() != p8[i].argmax()],
        "input_saturation": int(((xq == 127) | (xq == -128)).sum()),
    }
    return comp, p32, p8


def golden_vectors(gold: list[dict], scaler, flat8: bytes) -> dict:
    """Pour chaque fenêtre brute, les valeurs que la carte doit retrouver."""
    qi = tt.inspect(flat8).inputs[0]
    G = {k: [] for k in ("feat", "x", "xq", "yq", "scores")}
    for g in gold:
        ft = F.compute(g["ax"], F.fs_window(g["t_us"]))
        x = scaler(transform(pd.DataFrame([dict(zip(F.FEATURES, ft.vector()))])))[0].astype(np.float32)
        r = tt.run(flat8, x[None])
        G["feat"].append(ft.vector())
        G["x"].append(x)
        G["xq"].append(tt.quantize(x, qi.scale, qi.zero_point))
        G["yq"].append(r["q"][0])
        G["scores"].append(r["y"][0])
    return {k: np.array(v) for k, v in G.items()}


def check_same_recordings(gold: list[dict], G: dict, feats: pd.DataFrame) -> int:
    """Les fenêtres témoins doivent être celles que le TP02 a testées : leurs caractéristiques,
    recalculées depuis les fichiers bruts de --data, doivent égaler les lignes de features.csv.
    Renvoie le nombre de fenêtres vérifiées."""
    rows = {f"{r.recording_id}@{r.start}": r for r in feats.itertuples()}
    n = 0
    for g, f in zip(gold, G["feat"]):
        if g["name"].startswith("synthetique"):
            continue
        r = rows.get(g["name"])
        if r is None or not np.allclose(f, [getattr(r, c) for c in F.FEATURES], rtol=1e-6, atol=1e-9):
            raise SystemExit(f"{g['name']} : les enregistrements de --data ne sont pas ceux des caractéristiques "
                             f"utilisées au TP02. Indiquez les mêmes données, par exemple --data datasets/motion-nano-v1")
        n += 1
    return n


def write_headers(firmware: Path, flat8: bytes, prep: dict, gold: list[dict], G: dict, model_version: str) -> list[Path]:
    """Les trois en-têtes compilés dans le firmware de la Nano."""
    firmware = Path(firmware)
    firmware.mkdir(parents=True, exist_ok=True)
    (firmware / "model_data.h").write_text(tt.c_array(flat8, "g_model", "artifacts/motion/model_int8.tflite "
                                                                         "(python -m tinyml2027.quantize_motion)"), encoding="utf-8", newline="\n")
    mean, std = prep["standardize"]["mean"], prep["standardize"]["std"]
    (firmware / "model_params.h").write_text("\n".join([
        "// Généré par python -m tinyml2027.quantize_motion : ne pas modifier à la main.",
        "// Prétraitement appris sur les sessions " + ", ".join(prep["fitted_on_sessions"]) + " (artifacts/motion/preprocessing.json).",
        "#pragma once",
        f'constexpr char kModelVersion[] = "{model_version}";',
        'constexpr char kFeatureSchema[] = "' + ";".join(prep["inputs"]) + '";',
        "constexpr int kNumClasses = 3;",
        'const char* const kLabels[kNumClasses] = {' + ", ".join(f'"{l}"' for l in LABELS) + "};",
        f"constexpr float kLogEpsRms = {_cf(prep['log_eps']['rms_g'])};",
        f"constexpr float kLogEpsBand = {_cf(prep['log_eps']['band_power_g2'])};",
        "const float kMean[4] = {" + ", ".join(_cf(v) for v in mean) + "};",
        "const float kStd[4] = {" + ", ".join(_cf(v) for v in std) + "};",
        "",
    ]), encoding="utf-8", newline="\n")
    lines = [
        "// Généré par python -m tinyml2027.quantize_motion : ne pas modifier à la main.",
        "// Golden vectors : fenêtres brutes de la session de test et cas synthétiques,",
        "// avec les valeurs attendues calculées en Python (float64) et par LiteRT desktop.",
        "#pragma once",
        f"constexpr int kNumGolden = {len(gold)};",
        f"constexpr float kTolRelFeature = {_cf(TOL['rel_feature'])};",
        f"constexpr int kTolDominantBins = {TOL['dominant_bins']};",
        f"constexpr int kTolInputLsb = {TOL['input_lsb']};",
        f"constexpr int kTolOutputLsb = {TOL['output_lsb']};",
        "const char* const kGoldenName[kNumGolden] = {" + ", ".join(f'"{g["name"]}"' for g in gold) + "};",
        "const int kGoldenLabel[kNumGolden] = {" + ", ".join(str(LABELS.index(g["label"])) for g in gold) + "};",
        "const float kGoldenAx[kNumGolden][256] = {",
        *["  {" + ", ".join(_cf(v) for v in g["ax"]) + "}," for g in gold], "};",
        "const unsigned long kGoldenT[kNumGolden][256] = {",
        *["  {" + ", ".join(str(int(v)) for v in g["t_us"]) + "}," for g in gold], "};",
        "const float kGoldenFeat[kNumGolden][4] = {",
        *["  {" + ", ".join(_cf(v) for v in f) + "}," for f in G["feat"]], "};",
        "const signed char kGoldenXq[kNumGolden][4] = {",
        *["  {" + ", ".join(str(int(v)) for v in q) + "}," for q in G["xq"]], "};",
        "const signed char kGoldenYq[kNumGolden][3] = {",
        *["  {" + ", ".join(str(int(v)) for v in q) + "}," for q in G["yq"]], "};",
        "",
    ]
    (firmware / "golden.h").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return [firmware / n for n in ("model_data.h", "model_params.h", "golden.h")]


def int8_layers(flat8: bytes) -> list[dict]:
    """Les paramètres entiers de chaque couche FULLY_CONNECTED, lus dans le fichier .tflite :
    poids int8 W (sorties x entrées), biais int32 b, échelle et zéro de l'entrée, des poids et de la sortie."""
    it = tt._interpreter(flat8)
    T = {t["index"]: t for t in it.get_tensor_details()}
    qp = lambda i: (float(T[i]["quantization_parameters"]["scales"][0]),  # noqa: E731
                    int(T[i]["quantization_parameters"]["zero_points"][0]))
    layers = []
    for op in it._get_ops_details():
        if op["op_name"] != "FULLY_CONNECTED":
            continue
        i, w, b = (int(v) for v in op["inputs"])
        o = int(op["outputs"][0])
        layers.append({"W": it.get_tensor(w).astype(np.int32), "b": it.get_tensor(b).astype(np.int64),
                       "in": qp(i), "w": qp(w), "out": qp(o)})
    return layers


def int8_by_hand(flat8: bytes, xq) -> dict:
    """Simulation NumPy de l’inférence quantifiée, avec remise à l’échelle flottante.

    Pour chaque couche : acc = somme((xq - zx) * Wq) + bq (int64 dans NumPy), remise à l'échelle par
    M = sx * sw / sy, ajout de zy, arrondi et saturation à [-128, 127]. Sur les couches
    cachées, la saturation basse à zy est la ReLU. La dernière étape dé-quantifie les codes
    de sortie, applique le softmax et quantifie avec l'échelle 1/256 et le zéro -128.
    Le softmax est flottant. Renvoie les codes de chaque étage."""
    L = int8_layers(flat8)
    q = np.asarray(xq, np.int64)
    out = {"xq": q.copy()}
    for k, l in enumerate(L):
        (sx, zx), (sw, _), (sy, zy) = l["in"], l["w"], l["out"]
        acc = (q - zx) @ l["W"].T.astype(np.int64) + l["b"]
        q = np.round(acc * (sx * sw / sy)) + zy
        q = np.clip(q, zy if k < len(L) - 1 else -128, 127).astype(np.int64)   # ReLU sur les couches cachées
        out[f"acc{k + 1}"], out[f"q{k + 1}"] = acc, q.copy()
    sy, zy = L[-1]["out"]
    z = (q - zy) * sy
    p = np.exp(z - z.max(axis=-1, keepdims=True))
    p /= p.sum(axis=-1, keepdims=True)
    out["yq"] = np.clip(np.round(p * 256) - 128, -128, 127).astype(np.int64)
    return out


def cpp_features() -> pd.DataFrame:
    """Compile pour le poste le code des caractéristiques du firmware (features.h + kissfft
    d'Arduino_TensorFlowLite) et l'exécute sur les fenêtres de golden.h. Même compilation que
    tests/test_features_cpp.py. Nécessite un compilateur C++ et les bibliothèques de setup.sh."""
    import shutil
    import subprocess
    import tempfile

    w64 = ROOT / ".tools/w64devkit/bin/g++.exe"          # Windows : installé par ./scripts/setup.sh
    cxx = (str(w64) if w64.exists() else None) or shutil.which("clang++") or shutil.which("g++")
    tflm = ROOT / ".arduino/user/libraries/Arduino_TensorFlowLite/src"   # kissfft officielle
    if not cxx:
        raise RuntimeError("pas de compilateur C++ : ./scripts/setup.sh (Windows), "
                           "xcode-select --install (macOS) ou sudo apt install g++ (Linux)")
    if not tflm.exists():
        raise RuntimeError("Arduino_TensorFlowLite non installée (./scripts/setup.sh)")
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "features_host"
        subprocess.run([cxx, "-std=c++14", "-O2", "-ffp-contract=off", f"-I{tflm}",
                        str(ROOT / "tests/cpp/features_host.cpp"), str(FIRMWARE / "kissfft_float.cpp"),
                        "-o", str(exe)], check=True)
        out = subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout
    rows = [line.split() for line in out.splitlines() if line]
    return pd.DataFrame([[n, *map(float, v)] for n, *v in rows], columns=["fenetre", *F.FEATURES, "fs_hz"])


def write_manifest(A: Path, flat8: bytes, flat32: bytes, prep: dict, cfg: dict, rep8, model_version: str) -> None:
    sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    (A / "release_manifest.json").write_text(json.dumps({
        "model_version": model_version,
        "model_int8_sha256": sha(flat8), "model_fp32_sha256": sha(flat32),
        "labels": LABELS, "feature_schema": prep["inputs"], "contract": prep["contract"],
        "train_sessions": cfg["train_sessions"], "test_session": cfg["test_session"],
        "runtime": "Arduino_TensorFlowLite @7948b85e (per-tensor INT8)",
        "board": "arduino:mbed_nano:nano33ble@4.6.0", "board_revision": "original (LSM9DS1)",
        "tolerances": TOL, "int8_input": asdict(rep8.inputs[0]), "int8_output": asdict(rep8.outputs[0]),
        "acceptance_status": "non testé sur carte",
    }, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--artifacts", default=ROOT / "artifacts/motion", type=Path)
    ap.add_argument("--data", default=ROOT / "data", type=Path)
    ap.add_argument("--model-version", default="motion-local",
                    help="nom de version annoncé par la carte (défaut motion-local ; "
                         "motion-v1 est réservé au modèle de référence du dépôt)")
    ap.add_argument("--firmware", default=FIRMWARE, type=Path, help="dossier qui reçoit les trois en-têtes")
    ap.add_argument("--no-headers", action="store_true", help="n'écrit aucun en-tête du firmware")
    args = ap.parse_args(argv)
    A = args.artifacts
    L = load(A)

    flat8, rep8 = convert(L["model"], L["calib"])
    (A / "model_int8.tflite").write_bytes(flat8)
    print(f"FP32 {len(L['flat32'])} octets, INT8 {len(flat8)} octets ; opérateurs {rep8.ops}")
    qi, qo = rep8.inputs[0], rep8.outputs[0]
    print(f"entrée int8 scale={qi.scale:.6g} zp={qi.zero_point} ; sortie int8 scale={qo.scale:.6g} zp={qo.zero_point}")

    # Comparaison FP32 / INT8 sur les MÊMES fenêtres de test
    feats, X, y = test_windows(L["cfg"], L["scaler"])
    comp, _, _ = compare(L["flat32"], flat8, feats, X, y, L["cfg"]["test_session"])
    (A / "comparison.json").write_text(json.dumps(comp, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"test {comp['test_session']} : accuracy FP32 {comp['accuracy']['fp32']:.3f}, INT8 {comp['accuracy']['int8']:.3f}, "
          f"accord {comp['agreement_fp32_int8']:.3f}, écart max de score {comp['max_abs_score_diff']:.4f}, "
          f"entrées saturées {comp['input_saturation']}")

    # Golden vectors, contrôlés contre la table du TP02
    gold = golden_windows(args.data, L["cfg"]["test_session"])
    G = golden_vectors(gold, L["scaler"], flat8)
    check_same_recordings(gold, G, feats)
    np.savez(A / "golden_vectors.npz", names=[g["name"] for g in gold], labels=[g["label"] for g in gold],
             ax=np.array([g["ax"] for g in gold]), t_us=np.array([g["t_us"] for g in gold]), **G)
    write_manifest(A, flat8, L["flat32"], L["prep"], L["cfg"], rep8, args.model_version)

    if args.no_headers:
        print(f"{len(gold)} golden vectors ; version {args.model_version} ; aucun en-tête écrit (--no-headers)")
        return 0
    out = write_headers(args.firmware, flat8, L["prep"], gold, G, args.model_version)
    where = out[0].parent.resolve()
    where = where.relative_to(ROOT).as_posix() if where.is_relative_to(ROOT) else where
    print(f"{len(gold)} golden vectors ; version {args.model_version} ; en-têtes écrits dans {where}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
