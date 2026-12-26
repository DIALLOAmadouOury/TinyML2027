#pragma once
#include <stdint.h>
#include "features.h"
struct Prediction {
  VibrationFeatures f;
  float x[3], p[4];
  int8_t xq[3], yq[4];
  uint32_t feat_us, invoke_us;
  int label, clipped;
  bool ok;
};
