// TinyML - Classification de vibrations P02 sur Nano 33 BLE Sense.
// R : REPLAY des vecteurs de reference; L : LIVE marche/arret; I : informations.
// Tous les calculs des caracteristiques et du modele sont effectues sur la carte.
#include <TensorFlowLite.h>
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/schema/schema_generated.h"
#include "model_config.h"
#include "model_data.h"
#include "model_identity.h"
#include "features.h"
#include "prediction.h"
#include "golden.h"

#if defined(NANO_REV2)
#include <Arduino_BMI270_BMM150.h>
const char kImuName[]="BMI270";
#else
#include <Arduino_LSM9DS1.h>
const char kImuName[]="LSM9DS1";
#endif

constexpr int kArenaSize=8192; // marge initiale ; arena_used mesure par le runtime
constexpr float kMinConfidence=0.60f; // seuil indicatif non calibre, pas une mesure de fiabilite
alignas(16) uint8_t tensor_arena[kArenaSize];
tflite::MicroInterpreter* interpreter=nullptr;
TfLiteTensor* input=nullptr;
TfLiteTensor* output=nullptr;
const char* init_error=nullptr;
bool imu_ok=false, live=false;
static float ring[kWindowSamples][3], window_xyz[kWindowSamples][3];
static uint32_t ring_time[kWindowSamples], window_time[kWindowSamples];
static uint32_t dt[kWindowSamples-1];
int write_index=0, filled=0, since_last=0;

static const char* initModel() {
  const tflite::Model* model=tflite::GetModel(g_model_int8);
  if (model->version()!=TFLITE_SCHEMA_VERSION) return "schema incompatible";
  static tflite::MicroMutableOpResolver<2> resolver;
  if (resolver.AddFullyConnected()!=kTfLiteOk) return "resolver FC";
  if (resolver.AddSoftmax()!=kTfLiteOk) return "resolver softmax";
  static tflite::MicroInterpreter impl(model,resolver,tensor_arena,kArenaSize);
  interpreter=&impl;
  if (interpreter->AllocateTensors()!=kTfLiteOk) return "AllocateTensors";
  input=interpreter->input(0); output=interpreter->output(0);
  if (!input||!output||input->type!=kTfLiteInt8||output->type!=kTfLiteInt8) return "type tenseur";
  if (input->dims->size!=2||input->dims->data[0]!=1||input->dims->data[1]!=3||
      output->dims->size!=2||output->dims->data[0]!=1||output->dims->data[1]!=4) return "dimensions";
  if (fabsf(input->params.scale-kInputScale)>1e-8f || input->params.zero_point!=kInputZeroPoint ||
      fabsf(output->params.scale-kOutputScale)>1e-8f || output->params.zero_point!=kOutputZeroPoint) return "quantification incoherente";
  return nullptr;
}

static int8_t quantize(float value, bool& clipped) {
  // np.rint : arrondi au plus proche, egalites vers l'entier pair.
  const float q=value/input->params.scale+input->params.zero_point;
  float rounded=floorf(q);
  const float fraction=q-rounded;
  if (fraction>0.5f || (fraction==0.5f && fmodf(fabsf(rounded),2.0f)!=0.0f)) rounded+=1.0f;
  clipped=rounded < -128.0f || rounded > 127.0f;
  if (rounded < -128.0f) return -128;
  if (rounded > 127.0f) return 127;
  return static_cast<int8_t>(rounded);
}

static Prediction classifyWindow(const float xyz[kWindowSamples][3]) {
  Prediction r={};
  if (!interpreter||init_error) return r;
  uint32_t t0=micros();
  r.f=computeFeatures(xyz);
  const float raw[]={r.f.rms_mg,r.f.mod_cv,r.f.crest};
  for (int i=0;i<3;++i) {
    r.x[i]=(raw[i]-kFeatureMean[i])/kFeatureScale[i];
    if (!isfinite(r.x[i])) return r;
    bool clipped=false;
    r.xq[i]=quantize(r.x[i],clipped);
    r.clipped+=clipped;
    input->data.int8[i]=r.xq[i];
  }
  r.feat_us=micros()-t0; t0=micros();
  r.ok=interpreter->Invoke()==kTfLiteOk;
  r.invoke_us=micros()-t0;
  if (!r.ok) return r;
  for (int c=0;c<4;++c) {
    r.yq[c]=output->data.int8[c];
    r.p[c]=(static_cast<int>(r.yq[c])-output->params.zero_point)*output->params.scale;
    if (r.yq[c]>r.yq[r.label]) r.label=c;
  }
  return r;
}

static bool featureClose(float actual,float expected) {
  return fabsf(actual-expected)<=1e-5f+1e-3f*fabsf(expected);
}

static void printInfo() {
  Serial.print("# firmware=vibration_inference_v02 imu="); Serial.println(kImuName);
  Serial.print("# model_sha256="); Serial.println(kModelSha256);
  Serial.print("# model_bytes="); Serial.print(g_model_int8_len);
  Serial.print(" arena_size="); Serial.print(kArenaSize);
  if (!init_error) { Serial.print(" arena_used="); Serial.println(static_cast<unsigned long>(interpreter->arena_used_bytes())); }
  else { Serial.print(" ERREUR init="); Serial.println(init_error); }
  Serial.print("# imu_ok="); Serial.print(imu_ok?"oui":"non");
  if (imu_ok) { Serial.print(" odr_nominal_hz="); Serial.print(IMU.accelerationSampleRate(),2); }
  Serial.println();
  Serial.print("# window_samples="); Serial.print(kWindowSamples);
  Serial.print(" hop_samples="); Serial.println(kHopSamples);
  Serial.println("# R=replay, L=live marche/arret, I=info");
}

static void replay() {
  if (init_error) { printInfo(); return; }
  live=false;
  int passed=0; uint32_t max_feat=0,max_inv=0;
  Serial.println("REPLAY debut");
  Serial.println("nom,rms_mg,mod_cv,crest,dxq,dyq,classe,attendu,feat_us,invoke_us,statut");
  for (int g=0;g<kNumGolden;++g) {
    const Prediction r=classifyWindow(kGoldenXYZ[g]);
    const bool feat_ok=featureClose(r.f.rms_mg,kGoldenFeatures[g][0]) &&
      featureClose(r.f.mod_cv,kGoldenFeatures[g][1]) && featureClose(r.f.crest,kGoldenFeatures[g][2]);
    int dx=0,dy=0;
    for (int i=0;i<3;++i) { const int d=abs(int(r.xq[i])-int(kGoldenXq[g][i])); if(d>dx) dx=d; }
    for (int i=0;i<4;++i) { const int d=abs(int(r.yq[i])-int(kGoldenYq[g][i])); if(d>dy) dy=d; }
    const bool ok=r.ok && feat_ok && dx<=1 && dy<=1 && r.label==kGoldenLabel[g];
    passed+=ok;
    if(r.feat_us>max_feat)max_feat=r.feat_us;
    if(r.invoke_us>max_inv)max_inv=r.invoke_us;
    Serial.print(kGoldenName[g]);Serial.print(',');
    Serial.print(r.f.rms_mg,6);Serial.print(',');Serial.print(r.f.mod_cv,6);Serial.print(',');Serial.print(r.f.crest,6);Serial.print(',');
    Serial.print(dx);Serial.print(',');Serial.print(dy);Serial.print(',');
    Serial.print(kLabels[r.label]);Serial.print(',');Serial.print(kLabels[kGoldenLabel[g]]);Serial.print(',');
    Serial.print(r.feat_us);Serial.print(',');Serial.print(r.invoke_us);Serial.print(',');
    Serial.println(ok?"OK":"ECART");
  }
  Serial.print("REPLAY RESUME n=");Serial.print(kNumGolden);Serial.print(" ok=");Serial.print(passed);
  Serial.print(" feat_us_max=");Serial.print(max_feat);Serial.print(" invoke_us_max=");Serial.println(max_inv);
  Serial.println(passed==kNumGolden?"REPLAY STATUT OK":"REPLAY STATUT ECHEC");
}

static bool snapshot(float& fs) {
  uint32_t lo=0xffffffffUL,hi=0;
  for(int n=0;n<kWindowSamples;++n) {
    const int idx=(write_index+n)%kWindowSamples;
    for(int j=0;j<3;++j) window_xyz[n][j]=ring[idx][j];
    window_time[n]=ring_time[idx];
    if(n>0) {
      const uint32_t d=window_time[n]-window_time[n-1]; // micros() peut deborder
      if(d==0||d>1000000UL) return false;
      dt[n-1]=d;
      if(d<lo)lo=d;
      if(d>hi)hi=d;
    }
  }
  const uint32_t max_dt=hi;
  // Mediane de 469 intervalles, sans tri ni allocation dynamique.
  while(lo<hi) {
    const uint32_t mid=lo+(hi-lo)/2;
    int count=0;
    for(int n=0;n<kWindowSamples-1;++n) count+=dt[n]<=mid;
    if(count>=(kWindowSamples-1+1)/2) hi=mid; else lo=mid+1;
  }
  const uint32_t elapsed=window_time[kWindowSamples-1]-window_time[0];
  if(elapsed==0) return false;
  fs=1000000.0f*(kWindowSamples-1)/elapsed;
  // Meme seuil de frequence que la collecte ; detection plus stricte des lacunes en live.
  return fs>=107.1f&&fs<=130.9f&&max_dt<=1.5f*lo;
}

static void liveStep() {
  float ax,ay,az;
  if(!IMU.accelerationAvailable()||IMU.readAcceleration(ax,ay,az)!=1) return;
  const uint32_t now=micros();
  if(!isfinite(ax)||!isfinite(ay)||!isfinite(az)) { filled=since_last=write_index=0;return; }
  ring[write_index][0]=ax;ring[write_index][1]=ay;ring[write_index][2]=az;ring_time[write_index]=now;
  write_index=(write_index+1)%kWindowSamples;
  if(filled<kWindowSamples) ++filled;
  ++since_last;
  if(filled<kWindowSamples||since_last<kHopSamples) return;
  since_last=0;
  const uint32_t proc_start=micros();
  float fs=0;
  if(!snapshot(fs)) { Serial.println("LIVE fenetre_invalide (cadence/lacune)");return; }
  const Prediction r=classifyWindow(window_xyz);
  if(!r.ok) { Serial.println("ERREUR Invoke");return; }
  const uint32_t proc_us=micros()-proc_start;
  Serial.print("LIVE ");Serial.print(kLabels[r.label]);
  if(r.p[r.label]<kMinConfidence)Serial.print(" (incertain)");
  for(int c=0;c<4;++c) {Serial.print(' ');Serial.print(kLabels[c]);Serial.print('=');Serial.print(r.p[c],4);}
  Serial.print(" | rms_mg=");Serial.print(r.f.rms_mg,3);
  Serial.print(" cv=");Serial.print(r.f.mod_cv,3);
  Serial.print(" crest=");Serial.print(r.f.crest,3);
  Serial.print(" fs=");Serial.print(fs,2);
  Serial.print(" clipped=");Serial.print(r.clipped);
  Serial.print(" feat_us=");Serial.print(r.feat_us);
  Serial.print(" invoke_us=");Serial.print(r.invoke_us);
  Serial.print(" proc_us=");Serial.println(proc_us);
}

void setup() {
  Serial.begin(115200);
  const uint32_t start=millis();
  while(!Serial&&millis()-start<3000){}
  imu_ok=IMU.begin();
  init_error=initModel();
  printInfo();
}
void loop() {
  while(Serial.available()>0) {
    const char c=Serial.read();
    if(c=='I'||c=='i') printInfo();
    else if(c=='R'||c=='r') replay();
    else if(c=='L'||c=='l') {
      if(init_error||!imu_ok) {printInfo();continue;}
      live=!live;write_index=filled=since_last=0;
      Serial.println(live?"LIVE debut (470 mesures, environ 4 s)":"LIVE fin");
    }
  }
  if(live)liveStep();
}
