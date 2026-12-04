
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ============================================================
# TP01 - Visualisation et analyse des données expérimentales
# Arduino Nano BLE Sense Lite - LSM9DS1
# ============================================================

# Dossiers du projet
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw"
RESULTS = ROOT / "results" / "tp01"
FIGURES = RESULTS / "figures"

FIGURES.mkdir(parents=True, exist_ok=True)

# Configuration graphique générale
plt.rcParams.update({
    "figure.dpi": 120,
    "font.size": 11,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
    "figure.titlesize": 16,
    "legend.fontsize": 10,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
})

# Conditions expérimentales
conditions = ["stationary", "periodic", "impact"]

labels = {
    "stationary": "Immobilité",
    "periodic": "Glissement",
    "impact": "Tapotements",
}

colors = {
    "stationary": "#16a34a",
    "periodic": "#2563eb",
    "impact": "#dc2626",
}

# Paramètres du traitement du signal
SESSION = "s01"
WINDOW_SIZE = 256
STEP_SIZE = 128

# Chargement des caractéristiques valides
features = pd.read_csv(RESULTS / "features.csv")
features = features.loc[features["valid"] == True].copy()

# Fonction de sauvegarde des graphiques
def save_figure(fig, filename):
    fig.tight_layout()
    fig.savefig(
        FIGURES / filename,
        dpi=300,
        bbox_inches="tight"
    )
    plt.close(fig)
    print(f"[OK] {filename}")


# Fonction de chargement des acquisitions
def load_recording(condition):
    files = sorted(
        (DATA / SESSION).glob(f"*_{condition}_*.csv")
    )

    if not files:
        raise FileNotFoundError(
            f"Aucun enregistrement pour {condition}"
        )

    return pd.read_csv(files[0])


# ============================================================
# 1. SIGNAUX D'ACCELERATION DES TROIS GESTES
# ============================================================

fig, axes = plt.subplots(
    3, 1,
    figsize=(12, 9),
    sharex=True
)

for ax, condition in zip(axes, conditions):

    df = load_recording(condition)
    t = df["t_us"] / 1e6

    for axis, color in zip(
        ["ax_g", "ay_g", "az_g"],
        ["#2563eb", "#16a34a", "#dc2626"]
    ):
        ax.plot(
            t,
            df[axis],
            label=axis,
            color=color,
            lw=0.8
        )

    ax.set_title(labels[condition])
    ax.set_ylabel("Accélération (g)")
    ax.legend(loc="upper right")

axes[-1].set_xlabel("Temps (s)")

fig.suptitle(
    "TP01 - Signaux d'accélération mesurés\n"
    "Arduino Nano BLE Sense Lite - Session s01",
    fontweight="bold"
)

save_figure(fig, "01_signaux.png")


# ============================================================
# 2. FENETRAGE GLISSANT
# ============================================================

df = load_recording("periodic")

t = df["t_us"].to_numpy() / 1e6
x = df["ax_g"].to_numpy()

fig, ax = plt.subplots(figsize=(12, 5))

ax.plot(
    t[:512],
    x[:512],
    color="#334155",
    lw=1.2,
    label="Signal ax"
)

window_colors = [
    "#2563eb",
    "#16a34a",
    "#f59e0b"
]

for i, start in enumerate([0, 128, 256]):

    end = start + WINDOW_SIZE

    ax.axvspan(
        t[start],
        t[end - 1],
        alpha=0.15,
        color=window_colors[i],
        label=f"Fenêtre {i + 1}"
    )

    ax.axvline(
        t[start],
        color=window_colors[i],
        linestyle="--",
        alpha=0.6
    )

ax.set_title(
    "Fenêtrage glissant - Recouvrement de 50 %",
    fontweight="bold"
)

ax.set_xlabel("Temps (s)")
ax.set_ylabel("Accélération ax (g)")
ax.legend(loc="upper right")

save_figure(fig, "02_fenetrage.png")


# ============================================================
# 3. ANALYSE FREQUENTIELLE FFT
# ============================================================

fig, axes = plt.subplots(
    3, 1,
    figsize=(11, 9),
    sharex=True
)

for ax, condition in zip(axes, conditions):

    df = load_recording(condition)

    # Sélection de la troisième fenêtre :
    # environ 2,18 à 4,35 secondes
    df = df.iloc[256:512]

    t = df["t_us"].to_numpy() / 1e6
    x = df["ax_g"].to_numpy()

    # Cadence mesurée à partir des horodatages
    fs = (len(t) - 1) / (t[-1] - t[0])

    # Suppression de la composante continue
    centered = x - np.mean(x)

    # Fenêtre de Hann
    window = np.hanning(len(x))

    # Transformée de Fourier rapide
    spectrum = np.fft.rfft(centered * window)

    freq = np.fft.rfftfreq(
        len(x),
        d=1 / fs
    )

    # Spectre d'amplitude unilatéral
    amplitude = 2 * np.abs(spectrum) / window.sum()

    # Correction des composantes DC et Nyquist
    amplitude[0] /= 2

    if len(x) % 2 == 0:
        amplitude[-1] /= 2

    ax.plot(
        freq,
        amplitude,
        color=colors[condition],
        lw=1.5
    )

    # Bande fréquentielle utilisée par le TP
    ax.axvspan(
        0.5,
        10,
        alpha=0.12,
        color="gray",
        label="Bande 0,5 - 10 Hz"
    )

    # Recherche du pic dominant dans la bande utile
    mask = (freq >= 0.5) & (freq <= 10)

    band_indices = np.flatnonzero(mask)

    if band_indices.size > 0:

        peak_idx = band_indices[
            np.argmax(amplitude[band_indices])
        ]

        peak_freq = freq[peak_idx]
        peak_amp = amplitude[peak_idx]

        ax.scatter(
            peak_freq,
            peak_amp,
            color=colors[condition],
            edgecolor="black",
            s=45,
            zorder=5
        )

        ax.axvline(
            peak_freq,
            color=colors[condition],
            linestyle="--",
            alpha=0.5,
            label=f"Pic dans la bande : {peak_freq:.2f} Hz"
        )

    ax.set_xlim(0, 25)

    ax.set_title(
        f"{labels[condition]} - fs = {fs:.2f} Hz"
    )

    ax.set_ylabel("Amplitude (g)")
    ax.legend(loc="upper right")

axes[-1].set_xlabel("Fréquence (Hz)")

fig.suptitle(
    "Analyse fréquentielle FFT - Session s01\n"
    "Signal centré et fenêtre de Hann",
    fontweight="bold"
)

save_figure(fig, "03_fft.png")


# ============================================================
# 4. DISTRIBUTION DES QUATRE CARACTERISTIQUES
# ============================================================

columns = {
    "rms_g": "RMS (g)",
    "crest_factor": "Facteur de crête",
    "dominant_hz": "Fréquence dominante (Hz)",
    "band_power_g2": "Puissance de bande (g²)",
}

fig, axes = plt.subplots(
    2, 2,
    figsize=(12, 9)
)

for ax, (column, title) in zip(
    axes.flat,
    columns.items()
):

    values = [
        features.loc[
            features["condition"] == condition,
            column
        ].dropna()
        for condition in conditions
    ]

    boxes = ax.boxplot(
        values,
        patch_artist=True,
        widths=0.45,
        medianprops={
            "color": "#111827",
            "linewidth": 2
        }
    )

    for patch, condition in zip(
        boxes["boxes"],
        conditions
    ):
        patch.set_facecolor(colors[condition])
        patch.set_alpha(0.5)

    ax.set_xticks([1, 2, 3])

    ax.set_xticklabels([
        labels[c] for c in conditions
    ])

    ax.set_title(title, fontweight="bold")

    # Échelle logarithmique pour les grandeurs positives.
    # En présence de valeurs nulles, utiliser symlog.
    if column in ["rms_g", "band_power_g2"]:

        all_values = pd.concat(values)

        if (all_values > 0).all():
            ax.set_yscale("log")
        else:
            ax.set_yscale(
                "symlog",
                linthresh=1e-9
            )

fig.suptitle(
    "Distribution des quatre caractéristiques\n"
    f"{len(features)} fenêtres valides - 5 sessions",
    fontweight="bold"
)

save_figure(fig, "04_distributions.png")


# ============================================================
# 5. SEPARATION DES TROIS CLASSES
# ============================================================

fig, ax = plt.subplots(figsize=(10, 6))

for condition in conditions:

    subset = features.loc[
        features["condition"] == condition
    ]

    ax.scatter(
        subset["dominant_hz"],
        subset["rms_g"],
        color=colors[condition],
        label=(
            f"{labels[condition]} "
            f"({len(subset)} fenêtres)"
        ),
        alpha=0.7,
        edgecolors="white",
        linewidths=0.5,
        s=55
    )

if (features["rms_g"] > 0).all():
    ax.set_yscale("log")
else:
    ax.set_yscale("symlog", linthresh=1e-6)

ax.set_xlabel("Fréquence dominante (Hz)")
ax.set_ylabel("RMS (g)")

ax.set_title(
    "Séparation des trois classes\n"
    "Espace des caractéristiques RMS - Fréquence dominante",
    fontweight="bold"
)

ax.legend(loc="best")

save_figure(fig, "05_separation_classes.png")


# ============================================================
# RECAPITULATIF FINAL
# ============================================================

print()
print("=" * 60)
print("TP01 - VISUALISATION TERMINEE")
print("=" * 60)

print(f"Fenêtres valides analysées : {len(features)}")
print(f"Nombre de sessions : {features['session_id'].nunique()}")

print("\nRépartition des fenêtres :")

for condition in conditions:

    count = (
        features["condition"] == condition
    ).sum()

    print(f"  {labels[condition]:15s} : {count}")

print("\nMédianes des caractéristiques :")

print(
    features.groupby("condition")[
        [
            "rms_g",
            "crest_factor",
            "dominant_hz",
            "band_power_g2"
        ]
    ].median().to_string()
)

print(f"\nGraphiques enregistrés dans :\n{FIGURES}")

for path in sorted(FIGURES.glob("*.png")):
    print(f"  - {path.name}")

print("\nTraitement terminé avec succès.")
print("=" * 60)
