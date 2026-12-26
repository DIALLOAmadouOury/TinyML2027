#pragma once
#include <stdint.h>
constexpr int kWindowSamples = 470;
constexpr int kHopSamples = 235;
constexpr int kEnvelopeBlock = 9;
constexpr float kFeatureMean[3] = {6.897320271e+00f, 3.892868757e-01f, 3.069811821e+00f};
constexpr float kFeatureScale[3] = {4.225504875e+00f, 3.280768692e-01f, 1.533989072e+00f};
constexpr const char* kLabels[4] = {"repos", "continu", "intermittent_lent", "intermittent_rapide"};
constexpr float kInputScale = 1.295821648e-02f;
constexpr int kInputZeroPoint = -21;
constexpr float kOutputScale = 3.906250000e-03f;
constexpr int kOutputZeroPoint = -128;
