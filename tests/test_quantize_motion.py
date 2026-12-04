"""TP03 : les étapes de quantification appelées une à une par le notebook."""

import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tinyml2027 import quant_study as S, quantize_motion as Q, tflite_tools as tt

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "artifacts/motion"
need = pytest.mark.skipif(not (A / "model.keras").exists(), reason="lancez d'abord le TP02 (train_motion)")


@pytest.fixture(scope="module")
def art(tmp_path_factory):
    d = tmp_path_factory.mktemp("a")
    for f in ("model.keras", "model_fp32.tflite", "preprocessing.json", "training_config.json",
              "calibration_train.npy", "labels.json"):
        shutil.copy(A / f, d / f)
    return d


def _data_of_tp02(L, flat8):
    """Le dossier d'enregistrements dont viennent les caractéristiques du TP02 (data/ ou jeu publié)."""
    feats, _, _ = Q.test_windows(L["cfg"], L["scaler"])
    for data in (ROOT / "data", ROOT / "datasets/motion-nano-v1"):
        try:
            gold = Q.golden_windows(data, L["cfg"]["test_session"])
            G = Q.golden_vectors(gold, L["scaler"], flat8)
            Q.check_same_recordings(gold, G, feats)
            return data, gold, feats
        except SystemExit:
            continue
    pytest.fail("ni data/ ni datasets/motion-nano-v1 ne correspondent à features.csv")


def test_erreur_de_quantification_au_plus_un_demi_cran():
    s, z = 0.0187017, -57
    x = np.linspace((-128 - z) * s, (127 - z) * s, 1001)      # plage représentable
    err = np.abs(tt.dequantize(tt.quantize(x, s, z), s, z) - x)
    assert err.max() <= s / 2 + 1e-6
    assert tt.quantize(np.array([-5.0, 5.0]), s, z).tolist() == [-128, 127]   # au-delà : saturation


@pytest.mark.parametrize("hidden", [[], [8], [16, 16]])
def test_inference_entiere_a_la_main_egale_litert(hidden):
    rng = np.random.default_rng(0)
    X = rng.normal(size=(120, 4)).astype(np.float32)
    y = (X[:, 0] > 0).astype(int) + (X[:, 1] > 1).astype(int)
    import tensorflow as tf
    tf.keras.utils.set_random_seed(0)
    m = S.make_net(hidden)
    m.compile(optimizer="adam", loss="sparse_categorical_crossentropy")
    m.fit(X, y, epochs=5, verbose=0)
    flat8, rep = Q.convert(m, X)
    assert rep.ops == ["FULLY_CONNECTED"] * (len(hidden) + 1) + ["SOFTMAX"]
    qi = rep.inputs[0]
    hand = Q.int8_by_hand(flat8, tt.quantize(X, qi.scale, qi.zero_point))
    ref = tt.run(flat8, X)["q"].astype(np.int64)
    assert np.abs(hand["yq"] - ref).max() <= 1


def test_etude_resume_et_figure(tmp_path):
    study = pd.DataFrame([
        {"modele": "4-8-3 (TP02)", "params": 67, "validation": v, "n": 50, "fp32_octets": 2040, "int8_octets": 2176,
         "acc_fp32": 0.9, "acc_int8": 0.9, "accord": 1.0, "ecart_score_max": 0.02, "lsb_main_vs_litert": 0}
        for v in ("s01", "s02")] + [
        {"modele": "4-64-3", "params": 515, "validation": "s01", "n": 50, "fp32_octets": 3856, "int8_octets": 2808,
         "acc_fp32": 0.9, "acc_int8": 0.88, "accord": 0.98, "ecart_score_max": 0.05, "lsb_main_vs_litert": 1}])
    s = S.summarize(study)
    assert list(s.modele) == ["4-8-3 (TP02)", "4-64-3"] and s.fenetres.tolist() == [100, 50]
    assert s.int8_vs_fp32.iloc[1] < 0 < s.int8_vs_fp32.iloc[0]
    S.plot(s, tmp_path)
    assert (tmp_path / "quant_study.png").stat().st_size > 10_000


@need
def test_modele_int8_entier_et_par_tenseur(art):
    L = Q.load(art)
    flat8, rep = Q.convert(L["model"], L["calib"])
    assert rep.ops == ["FULLY_CONNECTED", "FULLY_CONNECTED", "SOFTMAX"]
    assert set(rep.tensor_dtypes.values()) <= {"int8", "int32"} and not rep.per_channel_tensors


@need
def test_no_headers_ne_touche_pas_le_firmware(art, tmp_path):
    L = Q.load(art)
    data, _, _ = _data_of_tp02(L, Q.convert(L["model"], L["calib"])[0])
    before = {p.name: p.read_bytes() for p in Q.FIRMWARE.glob("*.h")}
    assert Q.main(["--artifacts", str(art), "--data", str(data), "--no-headers"]) == 0
    assert {p.name: p.read_bytes() for p in Q.FIRMWARE.glob("*.h")} == before
    assert Q.main(["--artifacts", str(art), "--data", str(data), "--firmware", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["golden.h", "model_data.h", "model_params.h"]
    assert {p.name: p.read_bytes() for p in Q.FIRMWARE.glob("*.h")} == before


@need
def test_fenetres_temoins_issues_des_enregistrements_testes(art):
    L = Q.load(art)
    flat8, _ = Q.convert(L["model"], L["calib"])
    _, gold, feats = _data_of_tp02(L, flat8)
    gold[0]["ax"] = gold[0]["ax"] * 1.01        # un autre enregistrement du même nom
    with pytest.raises(SystemExit, match="ne sont pas ceux des caractéristiques"):
        Q.check_same_recordings(gold, Q.golden_vectors(gold, L["scaler"], flat8), feats)
