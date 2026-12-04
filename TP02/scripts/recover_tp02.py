import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf

from tinyml2027.train_motion import (
    transform, Scaler, metrics, fit_predict,
    LABELS, LOG_EPS, SEED, EPOCHS
)
from tinyml2027 import features as F

out = Path("artifacts/motion")

def save_json(name, data):
    (out / name).write_text(
        json.dumps(data, indent=2) + "\n",
        encoding="utf-8"
    )

print("[1/7] Chargement des donnees...", flush=True)

table = pd.read_csv("results/tp01/features.csv")
table = table[table.valid].copy()
table["y"] = table.condition.map(
    {c: i for i, c in enumerate(LABELS)}
)

train = table[table.session_id != "s05"]
test = table[table.session_id == "s05"]
sessions = sorted(train.session_id.unique())

assert len(train) == 204
assert len(test) == 51

print("[2/7] Pretraitement...", flush=True)

scaler = Scaler().fit(transform(train))
Xtr = scaler(transform(train))
Xte = scaler(transform(test))
ytr = train.y.to_numpy()
yte = test.y.to_numpy()

print("[3/7] Chargement du modele Keras...", flush=True)

model = tf.keras.models.load_model(
    out / "model.keras", compile=False
)

proba = model(
    Xte.astype(np.float32), training=False
).numpy()

print("[4/7] Evaluation des modeles...", flush=True)

results = {}

for kind in ("dummy", "logistic"):
    p, _ = fit_predict(kind, Xtr, ytr, Xte)
    results[kind] = metrics(yte, p)

results["dense"] = metrics(yte, proba)

print("[5/7] Recuperation de la validation croisee...", flush=True)

cv = {}

for kind in ("dummy", "logistic"):
    folds = []
    for held in sessions:
        tr = train[train.session_id != held]
        va = train[train.session_id == held]
        sc = Scaler().fit(transform(tr))

        p, _ = fit_predict(
            kind,
            sc(transform(tr)),
            tr.y.to_numpy(),
            sc(transform(va))
        )

        m = metrics(va.y.to_numpy(), p)

        folds.append({
            "validation_session": held,
            "accuracy": m["accuracy"],
            "macro_f1": m["macro_f1"]
        })

    cv[kind] = {
        "folds": folds,
        "macro_f1_mean": float(
            np.mean([f["macro_f1"] for f in folds])
        )
    }

cv["dense"] = {
    "folds": [
        {"validation_session": s, "macro_f1": v}
        for s, v in zip(
            sessions, [0.941, 0.980, 0.961, 1.000]
        )
    ],
    "macro_f1_mean": 0.970,
    "source": "Console entrainement initial",
    "rounded": True
}

print("[6/7] Export des fichiers...", flush=True)

np.save(
    out / "calibration_train.npy",
    Xtr.astype(np.float32)
)

save_json("labels.json", LABELS)

save_json("preprocessing.json", {
    "contract": "docs/DATA_CONTRACT.md v0.3",
    "window": {
        "n": F.N,
        "hop": F.HOP,
        "axis": "ax_g",
        "band_hz": list(F.BAND_HZ)
    },
    "inputs": [
        "log10(rms_g + 1e-6)",
        "crest_factor",
        "dominant_hz",
        "log10(band_power_g2 + 1e-12)"
    ],
    "log_eps": LOG_EPS,
    "standardize": {
        "mean": scaler.mean.tolist(),
        "std": scaler.std.tolist()
    },
    "fitted_on_sessions": sessions
})

save_json("training_config.json", {
    "seed": SEED,
    "epochs": EPOCHS,
    "optimizer": "adam lr=0.01",
    "batch_size": 16,
    "architecture": "4 -> Dense 8 ReLU -> Dense 3 softmax",
    "params": int(model.count_params()),
    "train_sessions": sessions,
    "test_session": "s05",
    "features_file": "results/tp01/features.csv",
    "versions": {
        "python": platform.python_version(),
        "tensorflow": tf.__version__,
        "numpy": np.__version__
    },
    "recovered_from_saved_model": True
})

save_json("metrics.json", {
    "cv_train": cv,
    "test": results
})

predictions = test[[
    "recording_id", "session_id",
    "condition", "start", "end", *F.FEATURES
]].copy()

predictions["pred"] = [
    LABELS[i] for i in proba.argmax(axis=1)
]

for i, label in enumerate(LABELS):
    predictions[f"p_{label}"] = proba[:, i]

predictions.to_csv(
    out / "test_predictions.csv",
    index=False,
    float_format="%.6g"
)

print("[7/7] Verification TFLite...", flush=True)

interpreter = tf.lite.Interpreter(
    model_path=str(out / "model_fp32.tflite")
)

interpreter.allocate_tensors()

inp = interpreter.get_input_details()[0]
output = interpreter.get_output_details()[0]

tflite_proba = []

for x in Xte.astype(np.float32):
    interpreter.set_tensor(
        inp["index"], x.reshape(1, 4)
    )
    interpreter.invoke()
    tflite_proba.append(
        interpreter.get_tensor(output["index"])[0].copy()
    )

tflite_proba = np.array(tflite_proba)

agreement = np.mean(
    proba.argmax(axis=1) ==
    tflite_proba.argmax(axis=1)
)

print("\n========== RESULTATS TP02 ==========")

for kind, m in results.items():
    print(
        f"{kind}: accuracy={m['accuracy']:.3f}, "
        f"macro-F1={m['macro_f1']:.3f}"
    )

print("\nMatrice de confusion:")
print(np.array(results["dense"]["confusion"]))

print("\nMoyennes du pretraitement:")
print(scaler.mean)

print("\nEcarts-types:")
print(scaler.std)

print("\nAccuracy TFLite:",
      np.mean(tflite_proba.argmax(axis=1) == yte))

print("Concordance Keras/TFLite:", agreement)

print("Ecart maximal des probabilites:",
      np.max(np.abs(proba - tflite_proba)))

print("\nRecuperation terminee avec succes.")
