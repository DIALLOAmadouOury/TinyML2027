
import argparse
import csv
import math
import os
import time

from datetime import datetime
from pathlib import Path
from statistics import median, pstdev

import serial

# ==================================================
# 1. PARAMETRES DE L'EXPERIENCE
# ==================================================

parser = argparse.ArgumentParser(
    description="Collecte automatique des vibrations"
)

parser.add_argument("--classe", required=True, choices=[
    "repos",
    "continu",
    "intermittent_lent",
    "intermittent_rapide"
])

parser.add_argument("--duree", type=float, default=None)
parser.add_argument(
    "--session",
    choices=["s01", "s02", "s03", "s04", "s05", "s06"],
    default=None,
    help="Session de collecte definitive ; sans option, campagne pilote"
)
parser.add_argument("--port", default="COM4")

parser.add_argument(
    "--position",
    required=True,
    choices=["p01", "p02", "p03"],
    help="Configuration physique du montage"
)

parser.add_argument(
    "--essai",
    required=True,
    type=int,
    choices=[1, 2, 3],
    help="Numero de la repetition independante"
)

args = parser.parse_args()

if args.duree is None:
    args.duree = 20 if args.session else 10

if not math.isfinite(args.duree) or args.duree <= 0:
    parser.error("La duree doit etre positive.")

if args.session and args.duree != 20:
    parser.error("La campagne definitive utilise 20 s utiles par essai.")
if args.session and args.position != "p02":
    parser.error("La campagne definitive utilise le montage p02.")

FREQUENCE_NOMINALE = 119
MARGE = 2
BAUDRATE = 115200

duree_totale = args.duree + 2 * MARGE
debut_utile = MARGE * 1_000_000
fin_utile = (MARGE + args.duree) * 1_000_000

# Format compact : maximum 40 caracteres pour Arduino
date = datetime.now().strftime("%y%m%d%H%M%S")

recording_id = (
    f"{args.classe}_{args.position}_"
    f"r{args.essai:02d}_{date}"
)

if len(recording_id) > 40:
    parser.error("Identifiant trop long pour Arduino.")

racine = (
    Path(__file__).resolve().parent.parent
    / "2-Training" / "dataset"
)
if args.session:
    racine = racine / "final" / args.session
else:
    racine = racine / "pilot"

for nom in [
    "accepted",
    "rejected",
    "raw_accepted",
    "previews"
]:
    (racine / nom).mkdir(parents=True, exist_ok=True)

# Ne pas remplacer un essai valide : seuls les essais rejetes sont a refaire.
if args.session:
    prefixe = f"{args.classe}_{args.position}_r{args.essai:02d}_"
    if any((racine / "accepted").glob(prefixe + "*.csv")):
        parser.error(f"Cet essai est deja accepte dans la session {args.session}.")


# ==================================================
# 2. SAUVEGARDE CSV
# ==================================================

def sauvegarder(fichier, donnees):

    with fichier.open(
        "x", newline="", encoding="utf-8"
    ) as f:

        writer = csv.writer(f)

        writer.writerow([
            "seq", "t_us", "ax_g", "ay_g", "az_g"
        ])

        writer.writerows(donnees)


# ==================================================
# 3. PREPARATION DE L'EXPERIENCE
# ==================================================

print("\n========== PREPARATION ==========")

print(f"Session : {args.session or 'pilot'}")
print(f"Classe : {args.classe}")
print(f"Position : {args.position}")
print(f"Essai : {args.essai}/3")
print(f"Identifiant : {recording_id}")
print(f"Port : {args.port}")
print(f"Duree utile : {args.duree} s")
print(f"Marge initiale : {MARGE} s")
print(f"Marge finale : {MARGE} s")
print(f"Duree totale : {duree_totale} s")

print("\nPreparez le smartphone et la carte.")
print("Activez le motif correspondant a la classe.")
print("Pour la classe repos, laissez le vibreur arrete.")

input("Appuyez sur ENTREE lorsque vous etes pret...")

mesures = []

stop_envoye = False
fin_recue = False
debut_recu = False
entete_recue = False

total_annonce = None
erreur = None


# ==================================================
# 4. ACQUISITION AUTOMATIQUE
# ==================================================

try:

    with serial.Serial(
        args.port,
        BAUDRATE,
        timeout=0.5
    ) as arduino:

        time.sleep(2)

        for seconde in range(3, 0, -1):
            print(f"Debut dans {seconde}...")
            time.sleep(1)

        arduino.reset_input_buffer()

        arduino.write(
            f"START {recording_id}\n".encode()
        )

        print(
            "\nAcquisition en cours. "
            "Ne touchez plus au materiel."
        )

        limite = (
            time.monotonic() + duree_totale + 10
        )

        try:

            while time.monotonic() < limite:

                ligne = arduino.readline().decode(
                    "utf-8",
                    errors="replace"
                ).strip()

                if not ligne:
                    continue

                if ligne.startswith("ERREUR"):
                    raise RuntimeError(ligne)

                if ligne.startswith("BEGIN "):

                    if not ligne.startswith(
                        f"BEGIN recording_id={recording_id} "
                    ):
                        raise RuntimeError(
                            "Identifiant BEGIN incorrect."
                        )

                    debut_recu = True
                    continue

                if ligne == "seq,t_us,ax_g,ay_g,az_g":
                    entete_recue = True
                    continue

                if ligne.startswith("END "):

                    if not ligne.startswith(
                        f"END recording_id={recording_id} "
                    ):
                        raise RuntimeError(
                            "Identifiant END incorrect."
                        )

                    total_annonce = int(
                        ligne.rsplit(" n=", 1)[1]
                    )

                    fin_recue = True
                    break

                if not (debut_recu and entete_recue):
                    continue

                valeurs = ligne.split(",")

                if len(valeurs) != 5:
                    raise RuntimeError(
                        f"Ligne invalide : {ligne}"
                    )

                seq = int(valeurs[0])
                t_us = int(valeurs[1])

                ax, ay, az = map(float, valeurs[2:])

                if seq != len(mesures):
                    raise RuntimeError(
                        "Sequence incorrecte."
                    )

                if not all(
                    map(math.isfinite, [ax, ay, az])
                ):
                    raise RuntimeError(
                        "Mesure non finie."
                    )

                if mesures and t_us <= mesures[-1][1]:
                    raise RuntimeError(
                        "Horodatage incorrect."
                    )

                mesures.append([
                    seq, t_us, ax, ay, az
                ])

                # Arret automatique selon le temps Arduino
                if (
                    t_us >= duree_totale * 1_000_000
                    and not stop_envoye
                ):

                    arduino.write(b"STOP\n")
                    stop_envoye = True

                    limite = time.monotonic() + 5

        finally:

            if not stop_envoye:
                arduino.write(b"STOP\n")

except (Exception, KeyboardInterrupt) as exc:

    erreur = str(exc) or "Acquisition interrompue"

print("\nAcquisition terminee.")
print("Vous pouvez maintenant arreter le vibreur.")


# ==================================================
# 5. EXTRACTION DU SIGNAL UTILE
# ==================================================

donnees = [
    ligne for ligne in mesures
    if debut_utile <= ligne[1] < fin_utile
]

n = len(donnees)

if erreur:
    print("ERREUR :", erreur)

acquisition_complete = (
    erreur is None
    and fin_recue
    and total_annonce == len(mesures)
    and len(mesures) > 0
    and mesures[0][1] == 0
    and mesures[-1][1] >= duree_totale * 1_000_000
    and n > 1
)

qualite_ok = False

if acquisition_complete:

    temps = [
        ligne[1] for ligne in donnees
    ]

    intervalles = [
        temps[i] - temps[i - 1]
        for i in range(1, n)
    ]

    duree_reelle = (
        temps[-1] - temps[0]
    ) / 1_000_000

    frequence = (n - 1) / duree_reelle

    intervalle_median = median(intervalles)

    frequence_ok = (
        0.9 * FREQUENCE_NOMINALE
        <= frequence <=
        1.1 * FREQUENCE_NOMINALE
    )

    lacunes_ok = (
        max(intervalles) <= 3 * intervalle_median
    )

    couverture_ok = (
        temps[0] - debut_utile <= 3 * intervalle_median
        and fin_utile - temps[-1] <= 3 * intervalle_median
    )

    qualite_ok = (
        frequence_ok
        and lacunes_ok
        and couverture_ok
    )

    print("\n========== CONTROLE QUALITE ==========")

    print(f"Classe : {args.classe}")
    print(f"Position : {args.position}")
    print(f"Essai : {args.essai}/3")

    print(f"Echantillons bruts : {len(mesures)}")
    print(f"Echantillons utiles : {n}")
    print(f"Duree mesuree : {duree_reelle:.3f} s")
    print(f"Frequence reelle : {frequence:.2f} Hz")

    print(
        f"Intervalle median : "
        f"{intervalle_median / 1000:.2f} ms"
    )

    print(
        f"Intervalle maximal : "
        f"{max(intervalles) / 1000:.2f} ms"
    )

    print("Sequences : OK")

    print(
        "Frequence :",
        "OK" if frequence_ok else "ECHEC"
    )

    print(
        "Lacunes :",
        "OK" if lacunes_ok else "ECHEC"
    )

    print(
        "Couverture :",
        "OK" if couverture_ok else "ECHEC"
    )

    for indice, axe in enumerate(
        ["X", "Y", "Z"], start=2
    ):

        signal = [
            ligne[indice] for ligne in donnees
        ]

        print(
            f"Ecart-type axe {axe} : "
            f"{pstdev(signal):.5f} g"
        )

else:

    print("Acquisition incomplete : essai non valide.")


# ==================================================
# 6. VISUALISATION DES SIGNAUX
# ==================================================

if n > 1 and len(mesures) > 1:

    try:

        import matplotlib.pyplot as plt

        temps_bruts = [
            ligne[1] / 1_000_000
            for ligne in mesures
        ]

        fig, axes = plt.subplots(
            3,
            1,
            figsize=(11, 7),
            sharex=True
        )

        for indice, axe in enumerate(axes, start=2):

            axe.plot(
                temps_bruts,
                [ligne[indice] for ligne in mesures],
                linewidth=0.8
            )

            # Zone verte : signal utile
            axe.axvspan(
                MARGE,
                MARGE + args.duree,
                color="green",
                alpha=0.12
            )

            axe.set_ylabel(
                ["Ax", "Ay", "Az"][indice - 2] + " (g)"
            )

            axe.grid(alpha=0.25)

        axes[-1].set_xlabel("Temps (s)")

        fig.suptitle(
            f"Acquisition - {args.classe} - "
            f"{args.position} - essai {args.essai}"
        )

        fig.tight_layout()

        image = (
            racine / "previews"
            / f"{recording_id}.png"
        )

        fig.savefig(image, dpi=150)

        plt.close(fig)

        print(f"\nGraphique : {image}")

        if os.name == "nt":
            os.startfile(str(image))

    except Exception as exc:

        print("Visualisation indisponible :", exc)


# ==================================================
# 7. ACCEPTATION OU REJET
# ==================================================

print("\n========== VALIDATION ==========")

print(
    "Controle automatique :",
    "OK" if qualite_ok else "ECHEC"
)

decision = "n"

if qualite_ok:

    while True:

        decision = input(
            "Accepter cette acquisition ? (o/n) : "
        ).strip().lower()

        if decision in ("o", "n"):
            break

        print("Repondez uniquement par o ou n.")

if qualite_ok and decision == "o":

    fichier_brut = (
        racine / "raw_accepted"
        / f"{recording_id}.csv"
    )

    fichier_utile = (
        racine / "accepted"
        / f"{recording_id}.csv"
    )

    sauvegarder(fichier_brut, mesures)

    # Recentrage du temps et renumerotation
    t0 = donnees[0][1]

    donnees_utiles = [
        [i, ligne[1] - t0, *ligne[2:]]
        for i, ligne in enumerate(donnees)
    ]

    sauvegarder(fichier_utile, donnees_utiles)

    print("\nACQUISITION ACCEPTEE.")

    print(f"Donnees utiles : {fichier_utile}")
    print(f"Donnees brutes : {fichier_brut}")

else:

    fichier_rejete = (
        racine / "rejected"
        / f"{recording_id}.csv"
    )

    sauvegarder(fichier_rejete, mesures)

    print("\nACQUISITION REJETEE.")
    print(f"Donnees conservees : {fichier_rejete}")
