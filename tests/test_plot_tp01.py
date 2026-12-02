"""Script de tracé du TP01 : produit les images attendues, sans écran et sans carte."""

from pathlib import Path

import numpy as np
import pytest

from tinyml2027 import build_features, plot_tp01, recording, simulate

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets/motion-nano-v1"


def test_signal_from_published_dataset(tmp_path):
    out = plot_tp01.plot_signal(plot_tp01.resolve_recording("s01_periodic_t01", DATASET), tmp_path, show=False)
    assert out.name == "signal_s01_periodic_t01.png" and out.stat().st_size > 10_000
    assert plot_tp01.source_tag(DATASET / "raw/s01/s01_periodic_t01.csv") == "MESURE"


def test_signal_with_gaps_is_not_labelled_as_measure(tmp_path):
    df = simulate.inject_faults(simulate.recording("impact", seed=1), np.random.default_rng(0), n_drop=3)
    csv = tmp_path / "faux.csv"
    recording.write_csv(df, csv)
    assert plot_tp01.plot_signal(csv, tmp_path, show=False).exists()
    assert plot_tp01.source_tag(csv).startswith("SOURCE INCONNUE")


def test_features_figures(tmp_path):
    table, _ = build_features.build(DATASET)
    table.to_csv(tmp_path / "features.csv", index=False)
    outs = plot_tp01.plot_features(tmp_path / "features.csv", tmp_path, show=False)
    assert [o.name for o in outs] == ["features_boites.png", "features_nuages.png"]
    assert all(o.stat().st_size > 10_000 for o in outs)


def test_unknown_recording_fails_clearly():
    with pytest.raises(SystemExit, match="introuvable"):
        plot_tp01.resolve_recording("s09_impact_t01", DATASET)
