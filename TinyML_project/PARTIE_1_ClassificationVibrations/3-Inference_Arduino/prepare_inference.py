"""Prepare le sketch Arduino a partir du vrai modele INT8 et de 8 fenetres P02."""
from pathlib import Path
import json
import hashlib
import re
import shutil
import sys
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent.parent
TRAIN=ROOT/"2-Training"
MODELS=TRAIN/"models"
SKETCH=ROOT/"3-Inference_Arduino"/"vibration_inference"
sys.path.insert(0,str(TRAIN))
from quantification_vibrations import features, CLASSES, FEATURES, N, BLOCK


def cfloat(x):
    return f"{float(x):.9e}f"


def main():
    blob=(MODELS/"model_int8.tflite").read_bytes()
    meta=json.loads((MODELS/"metadata_int8.json").read_text())
    assert meta["window_samples"]==N and meta["envelope_block"]==BLOCK
    assert meta["classes"]==CLASSES and meta["features"]==FEATURES
    assert meta["int8_tflite_bytes"]==len(blob)
    model_header=(MODELS/"model_data.h").read_text()
    assert bytes(int(h,16) for h in re.findall(r"0x([0-9a-fA-F]{2})\b",model_header))==blob
    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError:
        import tensorflow as tf
        Interpreter = tf.lite.Interpreter
    interp=Interpreter(model_content=blob,num_threads=1)
    interp.allocate_tensors()
    per_channel = [t["name"] for t in interp.get_tensor_details()
                   if len(t["quantization_parameters"]["scales"]) > 1]
    if per_channel:
        raise ValueError(f"Modele Dense per-channel non compatible avec le contrat TP03 : {per_channel}. Relancer la quantification.")
    inp,out=interp.get_input_details()[0],interp.get_output_details()[0]
    assert inp["dtype"]==np.int8 and out["dtype"]==np.int8
    assert tuple(inp["shape"])==(1,3) and tuple(out["shape"])==(1,4)
    si,zi=inp["quantization"];so,zo=out["quantization"]
    assert np.isclose(si,meta["input_scale"],rtol=0,atol=1e-10) and zi==meta["input_zero_point"]
    assert np.isclose(so,meta["output_scale"],rtol=0,atol=1e-10) and zo==meta["output_zero_point"]
    mu=np.asarray(meta["mean"],dtype=np.float32);std=np.asarray(meta["scale"],dtype=np.float32)
    records=[]
    for c in CLASSES:
        for rep in (1,3):
            files=list((TRAIN/"dataset"/"pilot"/"accepted").glob(f"{c}_p02_r{rep:02d}_*.csv"))
            if len(files)!=1: raise ValueError(f"Acquisition inattendue : {c} r{rep}")
            xyz=pd.read_csv(files[0])[["ax_g","ay_g","az_g"]].to_numpy(dtype=np.float32)[:N]
            if xyz.shape!=(N,3) or not np.isfinite(xyz).all(): raise ValueError(files[0])
            # Les mesures sont codees en float32 dans le firmware. Comparaison exacte
            # du meme jeu de valeurs, avec accumulation float64 comme en Python.
            f=features(xyz.astype(np.float64)).astype(np.float32)
            x=(f-mu)/std
            xq=np.clip(np.rint(x/si+zi),-128,127).astype(np.int8)
            interp.set_tensor(inp["index"],xq[None,:]);interp.invoke()
            yq=interp.get_tensor(out["index"])[0].copy()
            k=int(np.argmax(yq))
            print(f"{c} r{rep}: RMS={f[0]:.4f}, CV={f[1]:.4f}, crest={f[2]:.4f}, xq={xq}, yq={yq}, prediction={CLASSES[k]}")
            records.append((f"{c}_r{rep:02d}",xyz,f,xq,yq,k))
    lines=["#pragma once",'#include "model_config.h"',f"constexpr int kNumGolden={len(records)};"]
    lines.append("constexpr const char* kGoldenName[kNumGolden]={"+",".join(json.dumps(r[0]) for r in records)+"};")
    lines.append("const float kGoldenXYZ[kNumGolden][kWindowSamples][3]={")
    for r in records:
        lines.append("  {")
        for a in range(0,N,5):
            lines.append("    "+",".join("{"+",".join(map(cfloat,row))+"}" for row in r[1][a:a+5])+",")
        lines.append("  },")
    lines.append("};")
    for name,length,typ,index,fmt in [("kGoldenFeatures",3,"float",2,cfloat),("kGoldenXq",3,"int8_t",3,lambda v:str(int(v))),("kGoldenYq",4,"int8_t",4,lambda v:str(int(v)))]:
        lines.append(f"const {typ} {name}[kNumGolden][{length}]={{")
        lines.extend("  {"+",".join(map(fmt,r[index]))+"}," for r in records)
        lines.append("};")
    lines.append("const int kGoldenLabel[kNumGolden]={"+",".join(str(r[5]) for r in records)+"};")
    SKETCH.mkdir(parents=True,exist_ok=True)
    for name in ("model_data.h","model_config.h"): shutil.copyfile(MODELS/name,SKETCH/name)
    (SKETCH/"golden.h").write_text("\n".join(lines)+"\n",encoding="utf-8")
    sha = hashlib.sha256(blob).hexdigest()
    (SKETCH/"model_identity.h").write_text(f'#pragma once\nconstexpr char kModelSha256[] = "{sha}";\n',encoding="utf-8")
    print("SHA256 modele :", sha)
    print(f"PREPARATION OK : {len(records)} vecteurs, {len(blob)} octets, sketch {SKETCH}")

if __name__=="__main__":
    main()
