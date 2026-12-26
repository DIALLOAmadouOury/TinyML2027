#ifndef VIBRATION_FEATURES_H
#define VIBRATION_FEATURES_H
#include <math.h>
#include "model_config.h"

// Identique au pretraitement Python : centrage de chaque axe, somme
// quadratique vectorielle, blocs RMS disjoints de 9, dernier bloc ignore.
struct VibrationFeatures { float rms_mg, mod_cv, crest; };
inline VibrationFeatures computeFeatures(const float xyz[kWindowSamples][3]) {
  double mean[3] = {0,0,0};
  for (int i=0;i<kWindowSamples;++i)
    for (int j=0;j<3;++j) mean[j] += xyz[i][j];
  for (int j=0;j<3;++j) mean[j] /= kWindowSamples;
  double sum=0, peak=0, blockSum=0, envSum=0, envSq=0;
  int blocks=0;
  for (int i=0;i<kWindowSamples;++i) {
    double p=0;
    for (int j=0;j<3;++j) {
      const double v=static_cast<double>(xyz[i][j])-mean[j];
      p+=v*v;
    }
    sum+=p;
    if (p>peak) peak=p;
    blockSum+=p;
    if ((i+1)%kEnvelopeBlock==0) {
      const double env=sqrt(blockSum/kEnvelopeBlock);
      envSum+=env; envSq+=env*env; ++blocks; blockSum=0;
    }
  }
  const double rms=sqrt(sum/kWindowSamples);
  const double mu=envSum/blocks;
  const double variance=envSq/blocks-mu*mu;
  VibrationFeatures f;
  f.rms_mg=static_cast<float>(1000*rms);
  f.mod_cv=static_cast<float>(sqrt(variance>0?variance:0)/(mu>1e-12?mu:1e-12));
  f.crest=static_cast<float>(sqrt(peak)/(rms>1e-12?rms:1e-12));
  return f;
}
#endif
