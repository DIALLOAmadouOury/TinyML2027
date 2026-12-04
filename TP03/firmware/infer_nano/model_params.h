// Généré par python -m tinyml2027.quantize_motion : ne pas modifier à la main.
// Prétraitement appris sur les sessions s01, s02, s03, s04 (artifacts/motion/preprocessing.json).
#pragma once
constexpr char kModelVersion[] = "motion-local";
constexpr char kFeatureSchema[] = "log10(rms_g + 1e-6);crest_factor;dominant_hz;log10(band_power_g2 + 1e-12)";
constexpr int kNumClasses = 3;
const char* const kLabels[kNumClasses] = {"stationary", "periodic", "impact"};
constexpr float kLogEpsRms = 1e-06f;
constexpr float kLogEpsBand = 1e-12f;
const float kMean[4] = {-1.94747328f, 4.69906977f, 5.15513173f, -4.77724841f};
const float kStd[4] = {0.985836661f, 2.37135594f, 3.51760429f, 2.23159802f};
