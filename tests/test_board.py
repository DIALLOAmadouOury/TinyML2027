"""TP03 : lecture de ce qu'affiche le firmware infer_nano (sans carte)."""

import json

from tinyml2027 import board as B

REPLAY = """# firmware=infer_nano 0.1.0 board_revision=original imu=LSM9DS1
# model_version=motion-local
# model_sha256=abc123
# model_bytes=2192 arena_size=4096 arena_used=788
# commandes : R = replay des golden vectors, L = live marche/arret
REPLAY debut
nom,rms,crest,dominant_hz,band_power,features,xq,yq,classe,attendu,feat_us,invoke_us,statut
s05_impact_t01@0,0.0033917,6.38233,7.7097,0.000001503,OK,0lsb,0lsb,impact,impact,659,109,OK
synthetique_constante,0.0000000,0.00000,0.0000,0.000000000,OK,0lsb,3lsb,stationary,stationary,173,91,ECART
REPLAY RESUME n=2 ok=1 feat_us_max=659 invoke_us_max=109
REPLAY STATUT ECHEC""".splitlines()

LIVE = """LIVE debut (premiere classification apres 256 mesures, ~2,2 s)
LIVE stationary stationary=0.95 periodic=0.01 impact=0.04 | rms=0.0006 crest=2.60 dom=9.01Hz fs=115.3 feat_us=663 invoke_us=108
LIVE impact (incertain) stationary=0.43 periodic=0.04 impact=0.53 | rms=0.0019 crest=4.55 dom=8.56Hz fs=115.4 feat_us=659 invoke_us=108
LIVE fenetre_invalide (lacune ou temps non croissant) : ignoree
LIVE fin""".splitlines()


def test_en_tete_garde_les_valeurs_avec_espaces():
    h = B.parse_header(REPLAY + ["ERREUR imu_begin : LSM9DS1 absent"])
    assert h["firmware"] == "infer_nano 0.1.0" and h["arena_used"] == "788" and h["model_bytes"] == "2192"
    assert h["errors"] == ["ERREUR imu_begin : LSM9DS1 absent"]


def test_tableau_et_resume_du_rejeu():
    table, summary = B.parse_replay(REPLAY)
    assert list(table.nom) == ["s05_impact_t01@0", "synthetique_constante"]
    assert list(table.yq_lsb) == [0, 3] and table.feat_us.max() == 659
    assert summary == {"n": 2, "ok": 1, "feat_us_max": 659, "invoke_us_max": 109, "statut": "ECHEC"}


def test_lignes_live_et_resume():
    df = B.parse_live(LIVE)
    assert list(df.classe) == ["stationary", "impact"] and list(df.incertain) == [False, True]
    s = B.live_summary(df, "stationary")
    assert s["n"] == 2 and s["corrects"] == 1 and s["incertain"] == 1
    assert s["counts"] == {"stationary": 1, "periodic": 0, "impact": 1}
    assert abs(s["meilleur_score_moyen"] - 0.74) < 1e-9
    assert B.live_summary(B.parse_live([]), None) == {"n": 0}


def test_rejeu_refuse_sans_en_tete_ou_autre_modele(tmp_path, capsys):
    m = tmp_path / "release_manifest.json"
    m.write_text(json.dumps({"model_int8_sha256": "abc123"}), encoding="utf-8", newline="\n")
    assert B.check_model({"model_sha256": "abc123"}, m)["meme_modele"]
    assert not B.check_model({"model_sha256": "023e01"}, m)["meme_modele"]
    assert not B.check_model({"model_sha256": "abc123"}, tmp_path / "absent.json")["meme_modele"]
    # Rejeu 8/8 mais lu sans en-tête (carte qui redémarre) : pas de SHA-256, donc refus.
    ok_sans_en_tete = [l for l in REPLAY if not l.startswith("#")][:-3] + [
        "REPLAY RESUME n=1 ok=1 feat_us_max=659 invoke_us_max=109", "REPLAY STATUT OK"]
    assert B.report_replay(ok_sans_en_tete, tmp_path / "r.txt") == 1
    assert "MODÈLE DIFFÉRENT" in capsys.readouterr().out


def test_resume_d_un_journal_enregistre(tmp_path):
    log = tmp_path / "live-stationary.txt"
    log.write_text("\n".join(["# hote_utc=2026-12-03T18:53:08+00:00 geste=stationary secondes=20", *LIVE]) + "\n",
                   encoding="utf-8", newline="\n")
    df, gesture = B.read_log(log)
    assert gesture == "stationary" and len(df) == 2
    assert B.summary_line(B.live_summary(df, gesture)).startswith(
        "2 fenêtres : stationary 1, periodic 0, impact 1 ; 1/2 stationary")
    out = tmp_path / "live.png"
    B.plot_live([log], out=out)
    assert out.stat().st_size > 10_000
