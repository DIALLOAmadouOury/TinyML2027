"""Entrainement final MLP P02 et conversion INT8. Aucune acquisition."""
from pathlib import Path
import argparse
import json
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix

TRAIN = Path(__file__).resolve().parent
DATA = TRAIN / "dataset" / "pilot" / "accepted"
MODELS = TRAIN / "models"
DOC = TRAIN.parent / "doc"
FIG = DOC / "figures"
CLASSES = ["repos", "continu", "intermittent_lent", "intermittent_rapide"]
SHORT = ["Repos", "Continu", "Lent", "Rapide"]
FEATURES = ["rms_mg", "mod_cv", "crest"]
FS_REF, N, HOP, BLOCK, SEED = 117.5, 470, 235, 9, 42


def features(xyz):
    z = xyz - xyz.mean(axis=0)
    power = np.sum(z*z, axis=1)
    rms = np.sqrt(power.mean())
    env = np.sqrt(power[:len(power)//BLOCK*BLOCK].reshape(-1, BLOCK).mean(axis=1))
    return np.array([1000*rms, env.std(ddof=0)/max(env.mean(), 1e-12),
                     np.sqrt(power.max())/max(rms, 1e-12)])


def load_windows():
    rows = []
    seen = set()
    for path in sorted(DATA.glob("*_p02_r*.csv")):
        m = re.fullmatch(r"(.+)_p02_r(0[1-3])_\d+\.csv", path.name)
        if not m or m[1] not in CLASSES:
            raise ValueError(f"Nom inattendu : {path.name}")
        c, rep = m[1], int(m[2])
        if (c, rep) in seen:
            raise ValueError(f"Doublon : {c}, {rep}")
        seen.add((c, rep))
        df = pd.read_csv(path)
        xyz = df[["ax_g", "ay_g", "az_g"]].to_numpy(dtype=float)
        t = df.t_us.to_numpy()
        if not np.isfinite(xyz).all() or not np.isfinite(t).all() or not (np.diff(t)>0).all() or not np.array_equal(df.seq.to_numpy(), np.arange(len(df))):
            raise ValueError(f"Acquisition invalide : {path.name}")
        for start in range(0, len(xyz)-N+1, HOP):
            rows.append(dict(recording=path.stem, repetition=rep, debut=start,
                             classe=c, **dict(zip(FEATURES, features(xyz[start:start+N])))))
    if seen != {(c,r) for c in CLASSES for r in (1,2,3)}:
        raise ValueError("Il faut exactement les 12 acquisitions P02.")
    d = pd.DataFrame(rows)
    if not np.isfinite(d[FEATURES].to_numpy()).all():
        raise ValueError("Caracteristiques non finies")
    assert len(d)==48
    return d


def train_model(d):
    # Reproduction du MLP scikit-learn du notebook d'exploration.
    p = make_pipeline(StandardScaler(), MLPClassifier(hidden_layer_sizes=(8,),
        activation="relu", solver="lbfgs", alpha=.01, max_iter=2000, random_state=SEED))
    p.fit(d[FEATURES], d.classe)
    scaler, mlp = p.steps[0][1], p.steps[1][1]
    order = [list(mlp.classes_).index(c) for c in CLASSES]
    params = dict(mean=scaler.mean_.astype(np.float32), scale=scaler.scale_.astype(np.float32),
                  w1=mlp.coefs_[0].astype(np.float32), b1=mlp.intercepts_[0].astype(np.float32),
                  w2=mlp.coefs_[1][:,order].astype(np.float32), b2=mlp.intercepts_[1][order].astype(np.float32))
    x = standardized(d, params)
    out = numpy_forward(x, params)
    expected = p.predict_proba(d[FEATURES])[:,order]
    np.testing.assert_allclose(out, expected, rtol=2e-5, atol=2e-6)
    return params


def standardized(d, p):
    return ((d[FEATURES].to_numpy(dtype=np.float32)-p["mean"])/p["scale"]).astype(np.float32)


def numpy_forward(x, p):
    h = np.maximum(x@p["w1"] + p["b1"], 0)
    z = h@p["w2"] + p["b2"]
    e = np.exp(z-z.max(axis=1, keepdims=True))
    return e/e.sum(axis=1, keepdims=True)


def names(prob):
    return np.array(CLASSES)[np.argmax(prob, axis=1)]


def metrics(y, pred):
    return dict(accuracy=float(accuracy_score(y,pred)),
                f1_macro=float(f1_score(y,pred,labels=CLASSES,average="macro",zero_division=0)))


def keras_model(tf, p):
    # Keras recoit des entrees deja standardisees : meme contrat que le firmware.
    model = tf.keras.Sequential([tf.keras.Input(shape=(3,), dtype=tf.float32),
        tf.keras.layers.Dense(8, activation="relu"),
        tf.keras.layers.Dense(4, activation="softmax")])
    model.set_weights([p["w1"],p["b1"],p["w2"],p["b2"]])
    return model


def serialized_per_channel(blob):
    # Inspecter les metadonnees stockees, non les tenseurs transformes par XNNPACK.
    from tensorflow.lite.python import schema_py_generated as schema
    model = schema.Model.GetRootAsModel(blob, 0)
    names = []
    for g in range(model.SubgraphsLength()):
        graph = model.Subgraphs(g)
        for j in range(graph.TensorsLength()):
            t = graph.Tensors(j)
            q = t.Quantization()
            if q is not None and q.ScaleLength() > 1:
                names.append(t.Name().decode("utf-8"))
    return names


def requantize_dense_per_tensor(blob, keras_model):
    # Repli explicite si le convertisseur laisse de vrais poids per-channel.
    # Les activations conservent leurs echelles calibrees sur le pli train.
    import flatbuffers
    from tensorflow.lite.python import schema_py_generated as schema
    model = schema.ModelT.InitFromObj(schema.Model.GetRootAsModel(blob, 0))
    if len(model.subgraphs) != 1:
        raise ValueError("Repli limite au MLP a un sous-graphe.")
    graph = model.subgraphs[0]
    dense_ops = [op for op in graph.operators
                 if max(model.operatorCodes[op.opcodeIndex].builtinCode,
                        model.operatorCodes[op.opcodeIndex].deprecatedBuiltinCode)
                 == schema.BuiltinOperator.FULLY_CONNECTED]
    if len(dense_ops)!=2:
        raise ValueError("Repli limite aux deux couches Dense du MLP.")
    weights=keras_model.get_weights()
    if len(weights)!=4:
        raise ValueError("Poids Keras inattendus")
    for j,op in enumerate(dense_ops):
        if len(op.inputs)!=3:
            raise ValueError("Dense sans trois tenseurs")
        inp,w,b=[graph.tensors[int(k)] for k in op.inputs]
        if w.type!=schema.TensorType.INT8 or b.type!=schema.TensorType.INT32:
            raise ValueError("Poids/biais non entiers")
        if len(inp.quantization.scale)!=1:
            raise ValueError("Activation non per-tensor")
        raw_w=np.asarray(weights[2*j],dtype=np.float32).T
        raw_b=np.asarray(weights[2*j+1],dtype=np.float32)
        if tuple(w.shape)!=raw_w.shape or tuple(b.shape)!=raw_b.shape:
            raise ValueError("Forme Dense incompatible")
        w_scale=np.float32(max(float(np.max(np.abs(raw_w)))/127,1e-12))
        b_scale=np.float32(float(inp.quantization.scale[0])*float(w_scale))
        w_codes=np.clip(np.rint(raw_w.astype(np.float64)/w_scale),-127,127).astype(np.int8)
        b_codes=np.rint(raw_b.astype(np.float64)/b_scale)
        if not np.all(np.abs(b_codes)<=np.iinfo(np.int32).max):
            raise ValueError("Biais hors plage int32")
        b_codes=b_codes.astype("<i4")
        for t,scale,codes in [(w,w_scale,w_codes),(b,b_scale,b_codes)]:
            if model.buffers[t.buffer].data is None or len(model.buffers[t.buffer].data)!=codes.nbytes:
                raise ValueError("Buffer Dense inattendu")
            model.buffers[t.buffer].data=np.frombuffer(codes.tobytes(),dtype=np.uint8).copy()
            t.quantization.scale=np.array([scale],dtype=np.float32)
            t.quantization.zeroPoint=np.array([0],dtype=np.int64)
            t.quantization.quantizedDimension=0
            t.quantization.min=None
            t.quantization.max=None
    builder=flatbuffers.Builder(4096)
    builder.Finish(model.Pack(builder),file_identifier=b"TFL3")
    result=bytes(builder.Output())
    if serialized_per_channel(result):
        raise ValueError("Requantification par tenseur incomplete")
    return result


def convert(tf, model, representative=None):
    if representative is None:
        return tf.lite.TFLiteConverter.from_keras_model(model).convert()

    def rep():
        for x in representative:
            yield [x[None,:].astype(np.float32)]

    # Le runtime Arduino du TP03 exige une seule echelle par tenseur.
    # TensorFlow 2.21 a laisse des poids MatMul per-channel avec le seul
    # drapeau Dense : desactiver aussi globalement la quantification par canal.
    errors = []
    raw_candidate = None
    for new_quantizer in (True, False):
        name = "MLIR" if new_quantizer else "legacy"
        try:
            converter = tf.lite.TFLiteConverter.from_keras_model(model)
            converter.optimizations = [tf.lite.Optimize.DEFAULT]
            if not hasattr(converter, "_experimental_disable_per_channel"):
                raise RuntimeError("Option globale per-tensor absente")
            converter._experimental_disable_per_channel = True
            if hasattr(converter, "_experimental_disable_per_channel_quantization_for_dense_layers"):
                converter._experimental_disable_per_channel_quantization_for_dense_layers = True
            converter.experimental_new_quantizer = new_quantizer
            converter.representative_dataset = rep
            converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
            converter.inference_input_type = tf.int8
            converter.inference_output_type = tf.int8
            blob = converter.convert()
            per_channel = serialized_per_channel(blob)
            if per_channel:
                raw_candidate = blob
                raise ValueError(f"Tenseurs encore per-channel dans le fichier : {per_channel}")
            it = interpreter(tf, blob)
            assert it.get_input_details()[0]["dtype"] == np.int8
            assert it.get_output_details()[0]["dtype"] == np.int8
            print(f"CONVERSION INT8 PER-TENSOR OK ({name}) - {len(blob)} octets")
            return blob
        except Exception as exc:
            errors.append(f"{name}: {exc}")
            print(f"Conversion {name} refusee : {exc}")
    if raw_candidate is not None:
        blob=requantize_dense_per_tensor(raw_candidate,model)
        it=interpreter(tf,blob)
        assert it.get_input_details()[0]["dtype"]==np.int8
        assert it.get_output_details()[0]["dtype"]==np.int8
        print(f"CONVERSION INT8 PER-TENSOR OK (requantification Dense explicite) - {len(blob)} octets")
        return blob
    raise RuntimeError("Aucune conversion INT8 per-tensor valide : " + " | ".join(errors))


def interpreter(tf, blob):
    try:
        from ai_edge_litert.interpreter import Interpreter, OpResolverType
    except ImportError:
        Interpreter = tf.lite.Interpreter
        OpResolverType = tf.lite.experimental.OpResolverType
    i = Interpreter(model_content=blob, num_threads=1,
                    experimental_op_resolver_type=OpResolverType.BUILTIN_REF)
    i.allocate_tensors()
    return i


def qparams(detail):
    scale,z = detail["quantization"]
    if scale <= 0:
        raise ValueError("Parametres quantifies invalides")
    return float(scale),int(z)


def infer(tf, blob, x, quantized):
    i=interpreter(tf,blob)
    inp,out=i.get_input_details()[0],i.get_output_details()[0]
    assert tuple(inp["shape"])==(1,3) and tuple(out["shape"])==(1,4)
    if quantized:
        assert inp["dtype"]==np.int8 and out["dtype"]==np.int8
        # Aucun tenseur de calcul float dans le modele INT8.
        assert not any(t["dtype"] in (np.float32,np.float64,np.float16) for t in i.get_tensor_details())
        per_channel = serialized_per_channel(blob)
        if per_channel:
            raise ValueError(f"Tenseurs per-channel incompatibles avec le contrat Arduino TP03 : {per_channel}")
        si,zi=qparams(inp); so,zo=qparams(out)
        raw=np.rint(x/si+zi)
        saturation=float(np.mean((raw<-128)|(raw>127)))
        inputs=np.clip(raw,-128,127).astype(np.int8)
    else:
        assert inp["dtype"]==np.float32 and out["dtype"]==np.float32
        inputs=x.astype(np.float32); saturation=0.0
    values=[]
    for row in inputs:
        i.set_tensor(inp["index"],row[None,:])
        i.invoke()
        v=i.get_tensor(out["index"])[0]
        values.append((v.astype(np.float32)-zo)*so if quantized else v)
    return np.array(values), saturation, inp, out


def header(blob):
    hexrows=["  "+", ".join(f"0x{x:02x}" for x in blob[k:k+12])+"," for k in range(0,len(blob),12)]
    return ("#pragma once\n#include <stdint.h>\n"
            "alignas(16) const unsigned char g_model_int8[] = {\n"
            +"\n".join(hexrows)+"\n};\n"
            +f"constexpr unsigned int g_model_int8_len = {len(blob)};\n")


def config_header(p, meta):
    def f(x): return f"{float(x):.9e}f"
    return ("#pragma once\n#include <stdint.h>\n"
            f"constexpr int kWindowSamples = {N};\nconstexpr int kHopSamples = {HOP};\nconstexpr int kEnvelopeBlock = {BLOCK};\n"
            +f"constexpr float kFeatureMean[3] = {{{', '.join(map(f,p['mean']))}}};\n"
            +f"constexpr float kFeatureScale[3] = {{{', '.join(map(f,p['scale']))}}};\n"
            +"constexpr const char* kLabels[4] = {"+", ".join(json.dumps(c) for c in CLASSES)+"};\n"
            +f"constexpr float kInputScale = {f(meta['input_scale'])};\nconstexpr int kInputZeroPoint = {meta['input_zero_point']};\n"
            +f"constexpr float kOutputScale = {f(meta['output_scale'])};\nconstexpr int kOutputZeroPoint = {meta['output_zero_point']};\n")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--float-only", action="store_true", help="Entrainement et verification NumPy, sans TensorFlow")
    args=parser.parse_args()
    for folder in (MODELS,DOC,FIG): folder.mkdir(parents=True,exist_ok=True)
    data=load_windows()
    tf=None
    if not args.float_only:
        try:
            import tensorflow as tf
        except ImportError:
            raise SystemExit("TensorFlow absent : utiliser l'environnement Python du TP03 ou --float-only.")
        tf.keras.utils.set_random_seed(SEED)
        print("TensorFlow :",tf.__version__)
    rows=[]; preds=[]
    for fold in (1,2,3):
        train=data[data.repetition!=fold]
        test=data[data.repetition==fold]
        assert set(train.recording).isdisjoint(test.recording)
        p=train_model(train)
        x=standardized(test,p); prob=numpy_forward(x,p)
        y=test.classe.to_numpy()
        a=names(prob)
        row=dict(pli=fold,n_train=len(train),n_test=len(test),**{f"float_{k}":v for k,v in metrics(y,a).items()})
        result=test[["recording","classe","repetition","debut"]].assign(pred_float=a)
        if tf is not None:
            model=keras_model(tf,p)
            np.testing.assert_allclose(model(x,training=False).numpy(),prob,rtol=2e-5,atol=2e-6)
            fp=convert(tf,model)
            q=convert(tf,model,standardized(train,p))
            fp_prob,_,_,_=infer(tf,fp,x,False)
            np.testing.assert_allclose(fp_prob,prob,rtol=2e-5,atol=2e-6)
            int_prob,sat,_,_=infer(tf,q,x,True)
            b=names(int_prob)
            row.update({f"int8_{k}":v for k,v in metrics(y,b).items()})
            row.update(changements=int(np.sum(a!=b)), erreur_max_proba=float(np.max(np.abs(fp_prob-int_prob))),
                       erreur_moy_proba=float(np.mean(np.abs(fp_prob-int_prob))), saturation_entree=sat,
                       tflite_fp32_octets=len(fp),tflite_int8_octets=len(q))
            result=result.assign(pred_int8=b)
        rows.append(row); preds.append(result)
    scores=pd.DataFrame(rows)
    predictions=pd.concat(preds,ignore_index=True)
    suffix="float" if tf is None else "int8"
    scores.to_csv(DOC/f"validation_mlp_{suffix}.csv",index=False)
    predictions.to_csv(DOC/f"predictions_mlp_{suffix}.csv",index=False)
    print("\nVALIDATION CROISEE — 3 plis, 8 acquisitions train / 4 evaluation")
    print(scores.to_string(index=False))
    # Refit final sur 12 acquisitions : uniquement pour deployment et calibration.
    final=train_model(data)
    np.savez(MODELS/"mlp_p02_float_weights.npz",**final,classes=np.array(CLASSES),features=np.array(FEATURES))
    fp_params=sum(final[k].size for k in ("w1","b1","w2","b2"))
    assert fp_params==68
    metadata=dict(window_samples=N,hop_samples=HOP,reference_hz=FS_REF,envelope_block=BLOCK,
                  features=FEATURES,classes=CLASSES,mean=final["mean"].tolist(),scale=final["scale"].tolist(),
                  training_windows=len(data),training_recordings=12,parameters=fp_params,
                  weights_fp32_bytes=fp_params*4, theoretical_weights_and_biases_int8_int32_bytes=3*8+8*4+(8+4)*4,
                  model_trained_on_all_p02=True,external_test=False)
    if tf is not None:
        x=standardized(data,final)
        keras=keras_model(tf,final)
        fp=convert(tf,keras); q=convert(tf,keras,x)
        fprob,_,_,_=infer(tf,fp,x,False)
        qprob,sat,inp,out=infer(tf,q,x,True)
        np.testing.assert_allclose(fprob,numpy_forward(x,final),rtol=2e-5,atol=2e-6)
        si,zi=qparams(inp); so,zo=qparams(out)
        metadata.update(input_scale=si,input_zero_point=zi,output_scale=so,output_zero_point=zo,
                        fp32_tflite_bytes=len(fp),int8_tflite_bytes=len(q),
                        calibration_windows=len(data),final_training_prediction_changes=int(np.sum(names(fprob)!=names(qprob))),
                        final_training_max_probability_error=float(np.max(np.abs(fprob-qprob))), final_training_saturation=sat)
        (MODELS/"model_float32.tflite").write_bytes(fp)
        (MODELS/"model_int8.tflite").write_bytes(q)
        (MODELS/"model_data.h").write_text(header(q),encoding="utf-8")
        (MODELS/"model_config.h").write_text(config_header(final,metadata),encoding="utf-8")
        fig,axes=plt.subplots(1,2,figsize=(9,4))
        for ax,col,title in zip(axes,["pred_float","pred_int8"],["Float32","INT8"]):
            cm=confusion_matrix(predictions.classe,predictions[col],labels=CLASSES)
            ax.imshow(cm,cmap="Blues",vmin=0)
            for i in range(4):
                for j in range(4):
                    ax.text(j,i,str(cm[i,j]),ha="center",va="center",color="white" if cm[i,j]>cm.max()*.55 else "#18314a")
            ax.set_xticks(range(4),SHORT,rotation=30); ax.set_yticks(range(4),SHORT)
            ax.set(xlabel="Predit",ylabel="Reel",title=title)
        fig.suptitle("MLP — validation croisee par acquisition, 48 fenetres P02")
        fig.tight_layout()
        fig.savefig(FIG/"14_comparaison_quantification.png",dpi=140,bbox_inches="tight")
        plt.close(fig)
        fig,axes=plt.subplots(1,2,figsize=(8,3.8))
        axes[0].bar(["FP32","INT8"],[len(fp),len(q)],color=["#2563eb","#059669"])
        axes[0].set_ylabel("Taille fichier TFLite (octets)")
        axes[1].bar(["FP32","INT8"],[scores.float_f1_macro.mean(),scores.int8_f1_macro.mean()],color=["#2563eb","#059669"])
        axes[1].set(ylim=(0,1.1),ylabel="F1 macro moyen (3 plis)")
        for ax in axes:
            for bars in ax.containers: ax.bar_label(bars,fmt="%.3g")
            ax.grid(axis="y",alpha=.2)
        fig.tight_layout(); fig.savefig(FIG/"15_taille_performance_quantification.png",dpi=140,bbox_inches="tight"); plt.close(fig)
        (MODELS/"metadata_int8.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
        print("\nCONVERSION REELLE FP32 / INT8")
    else:
        (MODELS/"metadata_float.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
        print("\nMODE FLOAT SEULEMENT — aucun TFLite genere.")
    print(json.dumps(metadata,indent=2))
    print("Modeles :",MODELS)
    print("Resultats :",DOC)


if __name__=="__main__":
    main()
