import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

src = Path("artifacts/motion")
out = Path("results/tp02/figures")
out.mkdir(parents=True, exist_ok=True)

metrics = json.loads((src / "metrics.json").read_text())
prep = json.loads((src / "preprocessing.json").read_text())
pred = pd.read_csv(src / "test_predictions.csv")
features = pd.read_csv("results/tp01/features.csv")
features = features[features.valid].copy()

models = ["dummy", "logistic", "dense"]
names = ["Majoritaire", "Logistique", "Reseau dense"]
labels = ["stationary", "periodic", "impact"]
gestes = ["Immobilite", "Glissement", "Tapotements"]
colors = ["#64748b", "#2563eb", "#16a34a"]
class_colors = ["#2563eb", "#16a34a", "#dc2626"]

plt.style.use("ggplot")
plt.rcParams.update({
    "figure.dpi": 120,
    "font.size": 11,
    "axes.titlesize": 13
})

def save(fig, name):
    fig.tight_layout()
    fig.savefig(out / name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("Figure creee :", name, flush=True)

# 01 - Comparaison globale
fig, ax = plt.subplots(figsize=(10, 5))
x = np.arange(3)
w = 0.25

cv = [metrics["cv_train"][m]["macro_f1_mean"]
      for m in models]
acc = [metrics["test"][m]["accuracy"]
       for m in models]
f1 = [metrics["test"][m]["macro_f1"]
      for m in models]

for offset, values, label, color in [
    (-w, cv, "Macro-F1 CV", colors[0]),
    (0, acc, "Accuracy test", colors[1]),
    (w, f1, "Macro-F1 test", colors[2])
]:
    bars = ax.bar(x + offset, values, w,
                  label=label, color=color)
    ax.bar_label(bars, fmt="%.3f", fontsize=9)

ax.set_xticks(x, names)
ax.set_ylim(0, 1.15)
ax.set_ylabel("Score")
ax.set_title("Comparaison des trois modeles")
ax.legend(loc="lower right")
save(fig, "01_comparaison_modeles.png")

# 02 - Validation croisee
fig, ax = plt.subplots(figsize=(9, 5))
sessions = ["s01", "s02", "s03", "s04"]

for model, name, color in zip(models, names, colors):
    values = [
        f["macro_f1"]
        for f in metrics["cv_train"][model]["folds"]
    ]
    ax.plot(sessions, values, "o-",
            linewidth=2, label=name, color=color)

ax.set_ylim(0, 1.08)
ax.set_ylabel("Macro-F1")
ax.set_xlabel("Session reservee a la validation")
ax.set_title("Validation croisee par session")
ax.legend()
save(fig, "02_validation_croisee.png")

# 03 - Matrices de confusion
fig, axes = plt.subplots(1, 3, figsize=(15, 5))

for ax, model, name in zip(axes, models, names):
    cm = np.array(metrics["test"][model]["confusion"])
    ax.imshow(cm, cmap="Blues", vmin=0, vmax=17)

    for i in range(3):
        for j in range(3):
            ax.text(j, i, str(cm[i, j]),
                    ha="center", va="center",
                    fontsize=16,
                    color="white" if cm[i, j] > 8 else "black")

    ax.set_xticks(range(3), gestes, rotation=35, ha="right")
    ax.set_yticks(range(3), gestes)
    ax.set_xlabel("Classe predite")
    ax.set_ylabel("Classe reelle")
    ax.set_title(name)
    ax.grid(False)

fig.suptitle("Matrices de confusion - Test s05")
save(fig, "03_matrices_confusion.png")

# 04 - Probabilites du reseau
fig, ax = plt.subplots(figsize=(12, 5))

pcols = ["p_" + c for c in labels]

for col, name, color in zip(pcols, gestes, class_colors):
    ax.plot(np.arange(len(pred)), pred[col],
            marker=".", linewidth=1.5,
            label=name, color=color)

for i in range(1, len(pred)):
    if pred.iloc[i]["condition"] != pred.iloc[i-1]["condition"]:
        ax.axvline(i - 0.5, color="black", linestyle="--")

ax.set_ylim(-0.03, 1.05)
ax.set_xlabel("Fenetre de test")
ax.set_ylabel("Probabilite de sortie")
ax.set_title("Probabilites de classification - Session s05")
ax.legend()
save(fig, "04_probabilites_prediction.png")

# 05 - Caracteristiques standardisees
X = np.column_stack([
    np.log10(features.rms_g + 1e-6),
    features.crest_factor,
    features.dominant_hz,
    np.log10(features.band_power_g2 + 1e-12)
])

mean = np.array(prep["standardize"]["mean"])
std = np.array(prep["standardize"]["std"])
Z = (X - mean) / std

titles = ["Log RMS", "Facteur de crete",
          "Frequence dominante", "Log puissance"]

fig, axes = plt.subplots(2, 2, figsize=(11, 8))

for j, ax in enumerate(axes.flat):
    data = [
        Z[(features.condition == c).to_numpy(), j]
        for c in labels
    ]

    bp = ax.boxplot(data, patch_artist=True)
    for patch, color in zip(bp["boxes"], class_colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.55)

    ax.set_xticks(range(1, 4), gestes)
    ax.axhline(0, color="black", linestyle="--")
    ax.set_title(titles[j])
    ax.set_ylabel("Valeur standardisee")

fig.suptitle("Distribution des caracteristiques - 255 fenetres")
save(fig, "05_caracteristiques_standardisees.png")

# 06 - Architecture du reseau
fig, ax = plt.subplots(figsize=(10, 7))

layers = [
    [(0, y) for y in np.linspace(-2, 2, 4)],
    [(1, y) for y in np.linspace(-3, 3, 8)],
    [(2, y) for y in np.linspace(-1.5, 1.5, 3)]
]

for left, right in zip(layers[:-1], layers[1:]):
    for a in left:
        for b in right:
            ax.plot([a[0], b[0]], [a[1], b[1]],
                    color="gray", alpha=0.25)

for layer, color in zip(layers, colors):
    for x, y in layer:
        ax.scatter(x, y, s=500,
                   color=color, zorder=3,
                   edgecolors="white")

for (_, y), name in zip(layers[0], titles):
    ax.text(-0.12, y, name,
            ha="right", va="center")

for (_, y), name in zip(layers[2], gestes):
    ax.text(2.12, y, name,
            ha="left", va="center")

ax.text(0, 3.6, "4 entrees", ha="center")
ax.text(1, 3.6, "8 neurones - ReLU", ha="center")
ax.text(2, 3.6, "3 sorties - Softmax", ha="center")
ax.set_title("Architecture du reseau dense - 67 parametres")
ax.set_xlim(-0.9, 2.9)
ax.set_ylim(-3.7, 4)
ax.axis("off")
save(fig, "06_architecture_reseau.png")

print("\nToutes les figures ont ete generees.")
print("Dossier :", out)
