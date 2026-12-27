"""Validation LIVE guidee : la carte calcule toutes les predictions."""
import argparse
import csv
import hashlib
import json
import re
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLASSES = ["repos", "continu", "intermittent_lent", "intermittent_rapide"]
INSTRUCTIONS = {
    "repos": "DESACTIVE le vibreur du smartphone.",
    "continu": "Active la vibration CONTINUE (sans pause).",
    "intermittent_lent": "Active le motif LENT : 1000 ms ON / 1000 ms OFF.",
    "intermittent_rapide": "Active le motif RAPIDE : 200 ms ON / 200 ms OFF.",
}
FIELDS = ["classe_attendue","temps_s","statut","classe_predite","correct","incertain",
          *[f"p_{c}" for c in CLASSES],"rms_mg","cv","crest","fs","clipped",
          "feat_us","invoke_us","proc_us","ligne_brute"]


def parse_line(line, expected, elapsed):
    base = dict(classe_attendue=expected, temps_s=round(elapsed,3), ligne_brute=line)
    if line.startswith("LIVE fenetre_invalide"):
        return dict(base, statut="invalide")
    if line.startswith("ERREUR"):
        return dict(base, statut="erreur_firmware")
    if not line.startswith("LIVE ") or line.startswith(("LIVE debut","LIVE fin")):
        return None
    match = re.match(r"^LIVE (\S+)(?: \(incertain\))? ", line)
    if not match or match[1] not in CLASSES:
        return dict(base, statut="non_interpretable")
    vals = dict(re.findall(r"([a-zA-Z0-9_]+)=(-?\d+(?:\.\d+)?)",line))
    required = CLASSES + ["rms_mg","cv","crest","fs","clipped","feat_us","invoke_us","proc_us"]
    if not all(k in vals for k in required):
        return dict(base, statut="non_interpretable")
    return dict(base, statut="valide", classe_predite=match[1], correct=int(match[1]==expected),
                incertain=int(" (incertain)" in line), **{f"p_{c}":float(vals[c]) for c in CLASSES},
                **{k:float(vals[k]) for k in ["rms_mg","cv","crest","fs"]},
                **{k:int(vals[k]) for k in ["clipped","feat_us","invoke_us","proc_us"]})


def summarize(rows, completed):
    result=[]
    for c in CLASSES:
        part=[r for r in rows if r["classe_attendue"]==c]
        valid=[r for r in part if r["statut"]=="valide"]
        result.append(dict(classe=c,termine=c in completed,valides=len(valid),
            correctes=sum(r["correct"] for r in valid),
            incertaines=sum(r["incertain"] for r in valid),
            fenetres_saturees=sum(r["clipped"]>0 for r in valid),
            invalides=sum(r["statut"]=="invalide" for r in part),
            autres_erreurs=sum(r["statut"] not in ("valide","invalide") for r in part),
            accuracy_conditionnelle=sum(r["correct"] for r in valid)/len(valid) if valid else None,
            fs_moyenne=sum(r["fs"] for r in valid)/len(valid) if valid else None,
            proc_us_max=max((r["proc_us"] for r in valid),default=None)))
    return result


def save_results(out, rows, completed, sha, duration, error, selected, note_montage):
    with (out/"predictions_live.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(rows)
    summary=summarize(rows,completed)
    (out/"resume_live.json").write_text(json.dumps(dict(model_sha256=sha,duree_cible_s=duration,
        complet=set(completed)==set(selected) and error is None,erreur=error,classes_testees=selected,
        note_montage=note_montage,classes=summary),
        ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("\n========== RESULTAT DU TEST LIVE ==========")
    for r in summary:
        if r['classe'] not in selected:
            print(f"{r['classe']:21s} : non testee")
            continue
        print(f"{r['classe']:21s} : {r['correctes']}/{r['valides']} correctes, "
              f"{r['invalides']} invalides, {r['incertaines']} incertaines, "
              f"{r['fenetres_saturees']} avec saturation, traitement max={r['proc_us_max']} us")
    print("Preuves :",out)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        cm=np.zeros((4,4),dtype=int)
        for r in rows:
            if r["statut"]=="valide":
                cm[CLASSES.index(r["classe_attendue"]),CLASSES.index(r["classe_predite"])]+=1
        names=["Repos","Continu","Lent","Rapide"]
        fig,axes=plt.subplots(1,2,figsize=(10,4.4))
        ax=axes[0]; ax.imshow(cm,cmap="Blues",vmin=0)
        for i in range(4):
            for j in range(4):
                ax.text(j,i,str(cm[i,j]),ha="center",va="center",
                        color="white" if cm[i,j]>cm.max()*.55 else "#18314a")
        ax.set(xticks=range(4),yticks=range(4),xticklabels=names,yticklabels=names,
               xlabel="Prediction Arduino",ylabel="Regime commande",title="Fenêtres valides uniquement")
        ax=axes[1]; x=np.arange(4); width=.25
        ax.bar(x-width,[r["correctes"] for r in summary],width,label="Correctes",color="#059669")
        ax.bar(x,[r["valides"]-r["correctes"] for r in summary],width,label="Incorrectes",color="#d97706")
        ax.bar(x+width,[r["invalides"]+r["autres_erreurs"] for r in summary],width,label="Rejetees / erreurs",color="#dc2626")
        ax.set(xticks=x,xticklabels=names,ylabel="Nombre de decisions",title="Toutes les decisions observees")
        ax.legend(fontsize=8);ax.grid(axis="y",alpha=.2)
        fig.suptitle("Validation LIVE sur carte — " + ("test termine" if set(completed)==set(selected) and error is None else "test interrompu"))
        fig.tight_layout(); fig.savefig(out/"validation_live.png",dpi=150,bbox_inches="tight")
        plt.close(fig)
    except ImportError as exc:
        print("PNG indisponible :",exc)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",default="COM4")
    parser.add_argument("--duree",type=float,default=15)
    parser.add_argument("--classe",choices=CLASSES,help="Tester uniquement un regime")
    parser.add_argument("--note-montage",default="P02 nominal, distance environ 3 cm",help="Conditions du montage pour le journal")
    args=parser.parse_args()
    selected=[args.classe] if args.classe else CLASSES
    if not 8<=args.duree<=60:
        parser.error("Duree de test entre 8 et 60 secondes.")
    import serial
    sha=hashlib.sha256((ROOT/"2-Training"/"models"/"model_int8.tflite").read_bytes()).hexdigest()
    out=ROOT/"doc"/"evidence_live"/datetime.now().strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True,exist_ok=False)
    rows=[];completed=[];error=None;active=False
    print("Ferme Miniterm. Place la carte et le smartphone comme au montage P02.")
    print("La carte effectue les predictions : Python enregistre et compare uniquement.")
    with (out/"journal_serie.txt").open("w",encoding="utf-8",buffering=1) as log:
        def note(s):
            print(s,flush=True); log.write("# "+s+"\n")
        try:
            with serial.Serial(args.port,115200,timeout=.2,write_timeout=2) as ser:
                time.sleep(2)
                ser.reset_input_buffer()
                buffer=b""
                def read():
                    nonlocal buffer
                    part=ser.readline()
                    if not part: return None
                    buffer+=part
                    if not buffer.endswith(b"\n"): return None
                    line=buffer.decode("utf-8",errors="replace").strip()
                    buffer=b""
                    if line: log.write(line+"\n")
                    return line or None
                def wait_for(predicate,timeout=10,on_line=None):
                    deadline=time.monotonic()+timeout
                    while time.monotonic()<deadline:
                        line=read()
                        if line is None: continue
                        if on_line: on_line(line)
                        if predicate(line): return line
                    raise TimeoutError("Pas de reponse attendue du firmware.")
                def send(c):
                    log.write("# COMMANDE "+c+"\n")
                    ser.write(c.encode("ascii"));ser.flush()
                try:
                    send("I")
                    info=[]
                    wait_for(lambda line:line.startswith("# R=replay"),on_line=info.append)
                    if not any("firmware=vibration_inference_v02" in x for x in info):
                        raise RuntimeError("Firmware v02 attendu. Verifier le televersement.")
                    if not any(x==f"# model_sha256={sha}" for x in info):
                        raise RuntimeError("SHA256 du modele embarque different du fichier local.")
                    if not any("# imu_ok=oui" in x for x in info):
                        raise RuntimeError("IMU non initialisee.")
                    note("Identite du modele et IMU verifiees : "+sha)
                    send("R") # arrete un eventuel LIVE et verifie les vecteurs
                    verdict=wait_for(lambda line:line.startswith("REPLAY STATUT"),on_line=print)
                    if verdict!="REPLAY STATUT OK": raise RuntimeError(verdict)
                    note("Montage : "+args.note_montage)
                    for i,c in enumerate(selected,1):
                        note(f"\n========== TEST {i}/{len(selected)} : {c.upper()} ==========")
                        note(INSTRUCTIONS[c])
                        input("Quand le motif est stable et le montage immobile, appuie sur ENTREE...")
                        for n in (3,2,1): print(f"Debut dans {n}...",flush=True);time.sleep(1)
                        send("L")
                        wait_for(lambda line:line.startswith("LIVE debut"))
                        active=True;start=time.monotonic()
                        note(f"TEST EN COURS : {c}. Ne touche plus au materiel pendant {args.duree:g} s.")
                        def collect(line):
                            r=parse_line(line,c,time.monotonic()-start)
                            if r is None: return
                            rows.append(r)
                            if r["statut"]=="valide":
                                print(f"  attendu={c:20s} predit={r['classe_predite']:20s} "
                                      f"{'OK' if r['correct'] else 'ERREUR'} "
                                      f"confiance={r['p_'+r['classe_predite']]:.3f} "
                                      f" saturation={r['clipped']}",flush=True)
                            else: print("  "+line,flush=True)
                        while time.monotonic()-start<args.duree:
                            line=read()
                            if line: collect(line)
                        send("L")
                        wait_for(lambda line:line.startswith("LIVE fin"),on_line=collect)
                        active=False;completed.append(c)
                        note("TEST TERMINE. Tu peux modifier ou arreter le vibreur.")
                finally:
                    if active:
                        try: send("L")
                        except Exception: pass
        except (Exception,KeyboardInterrupt) as exc:
            error=str(exc) or type(exc).__name__
            note("TEST INTERROMPU : "+error)
        finally:
            save_results(out,rows,completed,sha,args.duree,error,selected,args.note_montage)
    if error: raise SystemExit(1)


if __name__=="__main__":
    main()
