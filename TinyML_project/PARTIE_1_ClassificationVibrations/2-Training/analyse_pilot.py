"""Analyse descriptive et reproductible des 12 essais pilotes P02 (sans ML).
Usage depuis n'importe quel dossier : python chemin/2-Training/analyse_pilot.py
Dependances : numpy, pandas, scipy, matplotlib.
"""
from pathlib import Path
import argparse
import re
import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d
from scipy.signal import periodogram, find_peaks
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

CLASSES = ["repos", "continu", "intermittent_lent", "intermittent_rapide"]
LABELS = ["Repos", "Continue", "Intermittente lente", "Intermittente rapide"]
SHORT = ["Repos", "Continue", "Lente", "Rapide"]
COLORS = ["#64748b", "#2878b5", "#14816f", "#c56b16"]
TARGETS = {"intermittent_lent": (0.5, 2.0), "intermittent_rapide": (2.5, 0.4)}
AXES = ["ax_g", "ay_g", "az_g"]

def lire(fichier):
    d = pd.read_csv(fichier)
    assert list(d.columns) == ["seq", "t_us", *AXES], fichier
    t = d.t_us.to_numpy(dtype=float) / 1e6
    x = d[AXES].to_numpy(dtype=float)
    assert len(t) > 1 and np.isfinite(x).all()
    assert np.array_equal(d.seq.to_numpy(), np.arange(len(t)))
    assert t[0] == 0 and np.all(np.diff(t) > 0)
    return t, x

def analyse(fichier, classe, repetition):
    t, x = lire(fichier)
    fs = (len(t)-1)/(t[-1]-t[0])
    # Centrage sur les mesures originales : variance de population et RMS dynamique.
    xc = x - x.mean(axis=0)
    sigma = xc.std(axis=0)
    rms = np.sqrt(np.mean(np.sum(xc**2, axis=1)))
    # Mise sur une grille reguliere uniquement pour analyse temporelle/spectrale.
    tu = np.arange(len(t))/fs
    xu = np.column_stack([np.interp(tu,t,x[:,j]) for j in range(3)])
    xu -= xu.mean(axis=0)
    window = max(1, round(0.08*fs))
    enveloppe = np.sqrt(uniform_filter1d(np.sum(xu**2,axis=1),
                                       size=window, mode="nearest"))*1000
    f,p = periodogram(enveloppe,fs=fs,window="hann",
                       detrend="constant", scaling="density")
    bande = (f>=0.25)&(f<=5.0)
    peak = f[bande][np.argmax(p[bande])]
    # Correlation de Pearson entre segments separes par chaque retard.
    lags = np.arange(round(.2*fs),round(3*fs)+1)
    ac = np.array([np.corrcoef(enveloppe[:-k],enveloppe[k:])[0,1] for k in lags])
    lag_s = lags/fs
    # Retard du plus grand maximum local dans 0,2-3 s, pas une preuve du fondamental.
    indices,_ = find_peaks(ac)
    if len(indices):
        imax = indices[np.argmax(ac[indices])]
        lag_peak, rho_peak = lag_s[imax],ac[imax]
    else:
        lag_peak,rho_peak = np.nan,np.nan
    rho_target = np.nan
    if classe in TARGETS:
        rho_target = ac[np.argmin(abs(lag_s-TARGETS[classe][1]))]
    metrics = dict(classe=classe,essai=repetition,fichier=fichier.name,
                   n=len(t),duree_s=t[-1],fs_hz=fs,
                   dt_med_ms=1e3*np.median(np.diff(t)),dt_max_ms=1e3*np.max(np.diff(t)),
                   sigma_x_mg=sigma[0]*1000,sigma_y_mg=sigma[1]*1000,
                   sigma_z_mg=sigma[2]*1000,rms_dyn_mg=rms*1000,
                   enveloppe_sigma_mg=enveloppe.std(),
                   pic_enveloppe_hz=peak,
                   puissance_pic_mg2_hz=np.max(p[bande]),
                   retard_pic_s=lag_peak,correlation_pic=rho_peak,
                   correlation_retard_cible=rho_target)
    fa,pa=periodogram(xu*1000,fs=fs,window="hann",detrend="constant",axis=0,scaling="density")
    pa=pa.sum(axis=1)
    return metrics,dict(t=t,x=xc*1000,tu=tu,e=enveloppe,f=f,p=p,lag=lag_s,ac=ac,fa=fa,pa=pa)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    base = Path(__file__).resolve().parent
    parser.add_argument("--data-dir",type=Path,default=base/"dataset"/"pilot"/"accepted")
    parser.add_argument("--out-dir",type=Path,default=base.parent/"doc")
    args = parser.parse_args()
    out = args.out_dir
    figdir = out/"figures"
    figdir.mkdir(parents=True,exist_ok=True)
    records,signals = [],{}
    for c in CLASSES:
        for i in range(1,4):
            files=list(args.data_dir.glob(f"{c}_p02_r{i:02d}_*.csv"))
            if len(files)!=1:
                raise ValueError(f"{c} / r{i:02d} : attendu 1 CSV, trouve {len(files)}")
            m,s=analyse(files[0],c,i)
            records.append(m)
            signals[c,i]=s
    df=pd.DataFrame(records)
    df.to_csv(out/"metriques_pilot_p02.csv",index=False,float_format="%.8g")
    df.groupby("classe",sort=False)[["fs_hz","sigma_x_mg","sigma_y_mg","sigma_z_mg",
                          "rms_dyn_mg","enveloppe_sigma_mg"]].agg(["mean","std"]).to_csv(
        out/"resume_metriques_pilot_p02.csv",float_format="%.8g")
    plt.rcParams.update({"font.size":11,"axes.spines.top":False,"axes.spines.right":False,
                         "axes.grid":True,"grid.alpha":.18,"figure.facecolor":"white",
                         "axes.facecolor":"white","axes.titlesize":12})
    def save(fig,name):
        fig.tight_layout(rect=(0,0,1,.95))
        fig.savefig(figdir/name,dpi=180,bbox_inches="tight")
        plt.close(fig)
    # 01 Qualite d'acquisition : toutes les repetitions.
    fig,ax=plt.subplots(1,2,figsize=(11.5,4.2))
    fig.suptitle("Contrôle qualité — 12 acquisitions utiles P02")
    for j,c in enumerate(CLASSES):
        m=df[df.classe==c]
        ax[0].scatter([j-.12,j,j+.12],m.fs_hz,color=COLORS[j],s=45,zorder=3)
        ax[1].scatter([j-.12,j,j+.12],m.dt_max_ms,color=COLORS[j],s=45,zorder=3)
    ax[0].axhline(119,ls="--",color="#666",label="Cadence nominale")
    ax[0].set_ylabel("Fréquence mesurée (Hz)")
    ax[0].legend(loc="upper left")
    ax[1].set_ylabel("Intervalle maximal (ms)")
    ax[1].set_ylim(0,10)
    for a in ax:
        a.set_xticks(range(4),["Repos","Continue","Lente","Rapide"])
        a.set_xlabel("Classe — 3 répétitions")
    save(fig,"01_qualite_acquisition.png")

    # 02 Signaux réels centraux, r01 de chaque classe, axes à échelle identique.
    fig,axs=plt.subplots(4,3,figsize=(12,8),sharex=True,sharey=True)
    fig.suptitle("Accélérations dynamiques centrées — première répétition de chaque classe")
    for j,c in enumerate(CLASSES):
        s=signals[c,1]
        for k in range(3):
            a=axs[j,k]
            a.plot(s["t"],s["x"][:,k],lw=.65,color=COLORS[j])
            if j==0: a.set_title(["Axe X","Axe Y","Axe Z"][k])
            if k==0: a.set_ylabel(SHORT[j]+"\n(mg)")
            if j==3: a.set_xlabel("Temps (s)")
            a.set_xlim(0,10)
    save(fig,"02_signaux_centres.png")

    # 03 Enveloppe : trois répétitions, en mg, axes communs.
    fig,axs=plt.subplots(4,1,figsize=(11.5,8),sharex=True,sharey=True)
    fig.suptitle("Enveloppe RMS locale (≈ 80 ms) — 12 essais")
    for j,c in enumerate(CLASSES):
        for i in range(1,4):
            s=signals[c,i]
            axs[j].plot(s["tu"],s["e"],lw=1,alpha=.72,
                        label=f"r{i:02d}",color=["#2878b5","#14816f","#c56b16"][i-1])
        axs[j].set_ylabel(SHORT[j]+"\n(mg)")
        axs[j].set_xlim(0,10)
        if j==0: axs[j].legend(ncol=3,loc="upper right")
    axs[-1].set_xlabel("Temps (s)")
    save(fig,"03_enveloppes_rms.png")

    # 04 Spectres d'enveloppe (échelle dB, référence 1 mg²/Hz, pas de normalisation arbitraire).
    fig,axs=plt.subplots(2,2,figsize=(11.5,7.2),sharex=True,sharey=True)
    fig.suptitle("Spectre de l’enveloppe RMS — pics mesurés et cadences théoriques")
    for j,c in enumerate(CLASSES):
        a=axs.flat[j]
        for i in range(1,4):
            s=signals[c,i]
            mask=(s["f"]>=.25)&(s["f"]<=5)
            a.plot(s["f"][mask],10*np.log10(np.maximum(s["p"][mask],1e-12)),
                   lw=1.2,label=f"r{i:02d}",color=["#2878b5","#14816f","#c56b16"][i-1])
        if c in TARGETS:
            a.axvline(TARGETS[c][0],ls="--",color="#333",label="Cadence programmée")
        a.set_title(LABELS[j])
        a.set_xlim(.25,5)
        if j%2==0: a.set_ylabel("DSP (dB réf. 1 mg²/Hz)")
        if j>=2: a.set_xlabel("Fréquence (Hz)")
        a.legend(fontsize=8,loc="best")
    save(fig,"04_spectres_enveloppe.png")

    # 05 Autocorrelation des regimes intermittents.
    fig,axs=plt.subplots(1,2,figsize=(11.5,4.5),sharey=True)
    fig.suptitle("Répétition de la forme d’enveloppe — autocorrélation")
    for a,c in zip(axs,CLASSES[2:]):
        for i in range(1,4):
            s=signals[c,i]
            a.plot(s["lag"],s["ac"],lw=1.1,label=f"r{i:02d}",
                   color=["#2878b5","#14816f","#c56b16"][i-1])
        a.axvline(TARGETS[c][1],ls="--",color="#333",label="Période programmée")
        a.axhline(0,color="#999",lw=.8)
        a.set_title(LABELS[CLASSES.index(c)])
        a.set_xlabel("Retard (s)")
        a.set_xlim(.2,3)
        a.legend(fontsize=8)
    axs[0].set_ylabel("Corrélation de Pearson (sans unité)")
    save(fig,"05_autocorrelation_enveloppe.png")

    # 06 RMS globale et ecarts-types sur les axes, moyenne ± SD des 3 essais.
    fig,axs=plt.subplots(1,2,figsize=(12,4.8))
    fig.suptitle("Caractéristiques d’amplitude — moyenne et dispersion des répétitions")
    for j,c in enumerate(CLASSES):
        vals=df[df.classe==c].rms_dyn_mg.to_numpy()
        axs[0].errorbar(j,vals.mean(),yerr=vals.std(ddof=1),fmt="o",color=COLORS[j],
                       capsize=5,markersize=7,zorder=3)
        axs[0].scatter([j-.14,j,j+.14],vals,facecolors="none",edgecolors=COLORS[j],s=32)
    axs[0].set_ylabel("RMS dynamique globale (mg)")
    axs[0].set_xticks(range(4),["Repos","Continue","Lente","Rapide"])
    axs[0].set_ylim(bottom=0)
    for k,col in enumerate(["sigma_x_mg","sigma_y_mg","sigma_z_mg"]):
        means=[df[df.classe==c][col].mean() for c in CLASSES]
        stds=[df[df.classe==c][col].std(ddof=1) for c in CLASSES]
        x=np.arange(4)+(k-1)*.22
        axs[1].bar(x,means,width=.2,yerr=stds,capsize=3,
                   color=["#2878b5","#14816f","#c56b16"][k],label=["X","Y","Z"][k])
    axs[1].set_xticks(range(4),["Repos","Continue","Lente","Rapide"])
    axs[1].set_ylabel("Écart-type de l’accélération (mg)")
    axs[1].legend()
    save(fig,"06_comparaison_metriques.png")
    # 07 Spectre de l'acceleration dynamique, somme des DSP sur les trois axes.
    fig,axs=plt.subplots(2,2,figsize=(11.5,7.2),sharex=True,sharey=True)
    fig.suptitle("Spectre de l’accélération dynamique — somme des trois axes")
    for j,c in enumerate(CLASSES):
        a=axs.flat[j]
        for i in range(1,4):
            s=signals[c,i]
            a.plot(s["fa"],10*np.log10(np.maximum(s["pa"],1e-12)),
                   lw=.8,alpha=.8,label=f"r{i:02d}",color=["#2878b5","#14816f","#c56b16"][i-1])
        a.set_title(LABELS[j])
        a.set_xlim(0,59)
        if j%2==0: a.set_ylabel("DSP (dB réf. 1 mg²/Hz)")
        if j>=2: a.set_xlabel("Fréquence mesurée (Hz)")
        a.legend(fontsize=8,loc="best")
    save(fig,"07_spectres_acceleration.png")
    print(df[["classe","essai","n","fs_hz","rms_dyn_mg","pic_enveloppe_hz","retard_pic_s","correlation_pic"]].round(3).to_string(index=False))
    print("7 PNG + 2 CSV :",out)

if __name__=="__main__":
    main()
