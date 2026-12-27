#ifndef VIBRATION_FEATURES_H
#define VIBRATION_FEATURES_H
#include <math.h>
#include "model_config.h"

// Meme pretraitement qu'en Python. Calcul float32 adapte au Cortex-M4F.
// Soustraire la premiere mesure avant le calcul de moyenne evite de
// sommer la gravite statique (~1 g) au lieu des petites fluctuations.
struct VibrationFeatures { float rms_mg, mod_cv, crest; };
inline VibrationFeatures computeFeatures(const float xyz[kWindowSamples][3]) {
  const float ref[3] = {xyz[0][0],xyz[0][1],xyz[0][2]};
  float mean[3] = {0,0,0};
  for (int i=0;i<kWindowSamples;++i)
    for (int j=0;j<3;++j) mean[j] += xyz[i][j]-ref[j];
  for (int j=0;j<3;++j) mean[j] /= kWindowSamples;
  float sum=0, peak=0, blockSum=0, envMean=0, envM2=0;
  int blocks=0;
  for (int i=0;i<kWindowSamples;++i) {
    float p=0;
    for (int j=0;j<3;++j) {
      const float v=(xyz[i][j]-ref[j])-mean[j];
      p+=v*v;
    }
    sum+=p;
    if (p>peak) peak=p;
    blockSum+=p;
    if ((i+1)%kEnvelopeBlock==0) {
      const float env=sqrtf(blockSum/kEnvelopeBlock);
      // Welford : variance de population stable, sans soustraction de grands carres.
      ++blocks;
      const float delta=env-envMean;
      envMean += delta/blocks;
      envM2 += delta*(env-envMean);
      blockSum=0;
    }
  }
  const float rms=sqrtf(sum/kWindowSamples);
  const float var=envM2/blocks;
  VibrationFeatures f;
  f.rms_mg=1000.0f*rms;
  f.mod_cv=sqrtf(var>0?var:0)/(envMean>1e-12f?envMean:1e-12f);
  f.crest=sqrtf(peak)/(rms>1e-12f?rms:1e-12f);
  return f;
}
#endif
