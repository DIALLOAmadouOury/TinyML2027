"""TP03 — la quantification INT8 fonctionne-t-elle sur plusieurs réseaux, et pas seulement le nôtre ?

  uv run python -m tinyml2027.quant_study [--features results/tp01/features.csv] [--test-session s05]

Sept réseaux de tailles différentes, tous déployables sur la Nano (FULLY_CONNECTED + SOFTMAX),
sont entraînés avec la recette du TP02, convertis en FP32 et en INT8, puis comparés.

Validation croisée « une session laissée de côté » sur les sessions d'ENTRAÎNEMENT :
pour chaque pli, le prétraitement, l'entraînement et la calibration INT8 utilisent les autres
sessions, et la comparaison FP32 / INT8 se fait sur la session laissée de côté.
La session de test du TP02 n'est jamais lue : cette étude ne sert pas à choisir le modèle
déployé, qui reste celui du TP02 (4-8-3).

Pour chaque réseau et chaque pli : taille des deux fichiers, accuracy FP32 et INT8, accord
des classes, plus grand écart de score, et écart en crans (LSB) entre l'inférence entière
recalculée à la main et l'interpréteur LiteRT.

Sorties : results/tp03/quant_study.csv (un pli par ligne), quant_study_summary.csv
(un réseau par ligne) et results/tp03/figures/quant_study.png.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import quantize_motion as Q, tflite_tools as tt, train_motion as T

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/tp03"

# nom -> couches cachées (ReLU). [] = régression logistique : une seule couche dense + softmax.
MODELS = {
    "4-3 (logistique)": [],
    "4-4-3": [4],
    "4-8-3 (TP02)": [8],
    "4-16-3": [16],
    "4-32-3": [32],
    "4-64-3": [64],
    "4-16-16-3": [16, 16],
}


def make_net(hidden: list[int]):
    import tensorflow as tf

    return tf.keras.Sequential([
        tf.keras.Input(shape=(4,), name="features"),
        *[tf.keras.layers.Dense(h, activation="relu") for h in hidden],
        tf.keras.layers.Dense(3, activation="softmax", name="scores"),
    ])


def train_net(hidden: list[int], X, y):
    """Même recette que le TP02 : graine, Adam 0,01, entropie croisée, 300 époques, paquets de 16."""
    import tensorflow as tf

    tf.get_logger().setLevel("ERROR")
    tf.keras.utils.set_random_seed(T.SEED)
    m = make_net(hidden)
    m.compile(optimizer=tf.keras.optimizers.Adam(0.01), loss="sparse_categorical_crossentropy")
    m.fit(X, y, epochs=T.EPOCHS, batch_size=16, verbose=0)
    return m


def one_fold(name: str, hidden: list[int], fit: pd.DataFrame, held: pd.DataFrame) -> dict:
    sc = T.Scaler().fit(T.transform(fit))
    Xf = sc(T.transform(fit)).astype(np.float32)
    Xh = sc(T.transform(held)).astype(np.float32)
    yh = held.y.to_numpy()
    m = train_net(hidden, Xf, fit.y.to_numpy())
    flat32 = Q.fp32_tflite(m)
    flat8, rep8 = Q.convert(m, Xf)                 # calibration : entrées d'entraînement du pli
    p32 = tt.run(flat32, Xh)["y"]
    r8 = tt.run(flat8, Xh)
    qi = rep8.inputs[0]
    hand = Q.int8_by_hand(flat8, tt.quantize(Xh, qi.scale, qi.zero_point))
    return {
        "modele": name, "params": int(m.count_params()), "validation": held.session_id.iloc[0],
        "n": int(len(Xh)), "fp32_octets": len(flat32), "int8_octets": len(flat8),
        "acc_fp32": float((p32.argmax(1) == yh).mean()), "acc_int8": float((r8["y"].argmax(1) == yh).mean()),
        "accord": float((p32.argmax(1) == r8["y"].argmax(1)).mean()),
        "ecart_score_max": float(np.abs(p32 - r8["y"]).max()),
        "lsb_main_vs_litert": int(np.abs(hand["yq"] - r8["q"].astype(np.int64)).max()),
    }


def run_study(table: pd.DataFrame, test_session: str, models: dict = MODELS, progress=print) -> pd.DataFrame:
    """Une ligne par (réseau, pli). `table` est la table des caractéristiques du TP01."""
    valid = table[table.valid].copy()
    valid["y"] = valid.condition.map({c: i for i, c in enumerate(T.LABELS)})
    train = valid[valid.session_id != test_session]          # le test est écarté ici, avant tout
    sessions = sorted(train.session_id.unique())
    if len(sessions) < 2:
        raise SystemExit("il faut au moins deux sessions d'entraînement pour la validation croisée")
    rows = []
    for name, hidden in models.items():
        t0 = time.time()
        for held in sessions:
            rows.append(one_fold(name, hidden, train[train.session_id != held], train[train.session_id == held]))
        r = pd.DataFrame([x for x in rows if x["modele"] == name])
        progress(f"{name:18s} {r.params.iloc[0]:4d} paramètres  FP32 {r.fp32_octets.iloc[0]:5d} o  "
                 f"INT8 {r.int8_octets.iloc[0]:5d} o  accuracy FP32 {r.acc_fp32.mean():.3f} INT8 {r.acc_int8.mean():.3f}  "
                 f"accord {r.accord.mean():.3f}  ({time.time() - t0:.0f} s)")
    return pd.DataFrame(rows)


def summarize(study: pd.DataFrame) -> pd.DataFrame:
    g = study.groupby("modele", sort=False)
    s = g.agg(params=("params", "first"), fp32_octets=("fp32_octets", "first"), int8_octets=("int8_octets", "first"),
              acc_fp32=("acc_fp32", "mean"), acc_int8=("acc_int8", "mean"), accord=("accord", "mean"),
              ecart_score_max=("ecart_score_max", "max"), lsb_main_vs_litert=("lsb_main_vs_litert", "max"),
              fenetres=("n", "sum")).reset_index()
    s["int8_vs_fp32"] = s.int8_octets / s.fp32_octets - 1
    return s


def plot(summary: pd.DataFrame, out_dir: Path | None = OUT / "figures", show: bool = False):
    import matplotlib.pyplot as plt

    x = np.arange(len(summary))
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    w = 0.38
    ax[0].bar(x - w / 2, summary.fp32_octets, w, label="FP32", color="#8da0cb")
    ax[0].bar(x + w / 2, summary.int8_octets, w, label="INT8", color="#fc8d62")
    for i, r in summary.iterrows():
        ax[0].text(i + w / 2, r.int8_octets, f"{r.int8_vs_fp32:+.0%}", ha="center", va="bottom", fontsize=8)
    ax[0].set_ylabel("taille du fichier .tflite (octets)")
    ax[0].set_title("Taille du fichier : FP32 contre INT8", fontsize=10)
    ax[1].bar(x - w / 2, summary.acc_fp32, w, label="FP32", color="#8da0cb")
    ax[1].bar(x + w / 2, summary.acc_int8, w, label="INT8", color="#fc8d62")
    ax[1].plot(x, summary.accord, "k.", ms=10, label="accord FP32 / INT8")
    ax[1].set_ylim(0, 1.05)
    ax[1].set_ylabel("accuracy en validation croisée")
    ax[1].set_title("Accuracy et accord des classes", fontsize=10)
    for a in ax:
        a.set_xticks(x, summary.modele, rotation=25, ha="right", fontsize=8)
        a.legend(fontsize=8, loc="lower right")
    fig.suptitle("MESURE — 7 réseaux, validation croisée sur les sessions d'entraînement (test jamais lu)", fontsize=10)
    fig.tight_layout()
    if out_dir is not None:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        fig.savefig(Path(out_dir) / "quant_study.png", dpi=150)
    if show:
        plt.show()
    else:
        plt.close(fig)
    return fig


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default=ROOT / "results/tp01/features.csv", type=Path)
    ap.add_argument("--test-session", default="s05")
    ap.add_argument("--out", default=OUT, type=Path)
    args = ap.parse_args(argv)
    t0 = time.time()
    study = run_study(pd.read_csv(args.features), args.test_session)
    summary = summarize(study)
    args.out.mkdir(parents=True, exist_ok=True)
    study.to_csv(args.out / "quant_study.csv", index=False, float_format="%.6g")
    summary.to_csv(args.out / "quant_study_summary.csv", index=False, float_format="%.6g")
    plot(summary, args.out / "figures")
    print(f"{len(summary)} réseaux x {study.validation.nunique()} plis en {time.time() - t0:.0f} s ; "
          f"session {args.test_session} jamais lue")
    print(f"accord FP32/INT8 minimal {summary.accord.min():.3f} ; écart max entre l'inférence entière à la main "
          f"et LiteRT : {summary.lsb_main_vs_litert.max()} LSB")
    print(f"résultats : {args.out / 'quant_study_summary.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
