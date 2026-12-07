#!/usr/bin/env python3
"""Harnais de simulation ngspice — Moog Ladder (reference authentique).
Mime EXACTEMENT la structure du testbench de reference (input_sine.cir) qui est validee.
Ne redéfinit PAS .param Ts (le core le définit).
"""
import os, subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

DIR = os.path.dirname(os.path.abspath(__file__))
NGSPICE = os.path.join(DIR, '..', 'ngspice')
CORE = 'moog_ladder_core_3904.cir'   # BJT realiste (MMBT3904-like) — robuste, cf. test D
RES = os.path.join(DIR, 'results')
os.makedirs(RES, exist_ok=True)

def run(nl, tag, timeout=300):
    path = os.path.join(DIR, f'_run_{tag}.cir')
    with open(path, 'w') as f:
        f.write(nl)
    r = subprocess.run([NGSPICE, path], cwd=DIR, capture_output=True, text=True, timeout=timeout)
    if 'ERROR' in r.stdout or 'fatal' in r.stdout.lower():
        print(f"  !! ngspice error sur {tag}:\n{r.stdout[-800:]}")
    return r

def read_csv(name):
    return np.loadtxt(os.path.join(DIR, name))

# =====================================================================
# AC (reponse en frequence lineaire)
# =====================================================================
def ac_response(cutoff, k, name, fmin=20, fmax=20000, dec=30):
    # NB: ngspice (44.2) bug — le fichier ne doit PAS commencer par .param (1er
    # ligne traitee comme nom de circuit -> "Undefined parameter"). Commentaire d'abord.
    nl = f"""* ac response cut={cutoff} k={k}
.param sampling_rate=48000
.param cutoff_hz={cutoff}
.param resonance_k={k}
.param cutoff_end_hz={{cutoff_hz}}
.param duration_s=1
.include "{CORE}"
VAC audio_in 0 DC 0 AC 1
.ac dec {dec} {fmin} {fmax}
.control
set out_path="{name}"
set filetype=ascii
run
wrdata $out_path v(out)
quit
.endc
.end
"""
    run(nl, name.replace('.csv',''))
    d = read_csv(name)
    f = d[:,0]; mag_db = 20*np.log10(np.sqrt(d[:,1]**2+d[:,2]**2))
    return f, mag_db

# =====================================================================
# Transitoire (meme structure que input_sine.cir / input_gated_sine.cir)
# =====================================================================
def transient(cutoff, k, freq, amp, tsettle, trecord, name, gated=False, gate_at=None, sr=96000):
    total = tsettle + trecord
    if gated:
        expr = (f"input_amp * sin(2*pi_val*freq_hz*time)"
                f" * ternary_fcn(time < gate_at, 1, ternary_fcn(time < gate_at+1e-6, 1-(time-gate_at)/1e-6, 0))")
    else:
        expr = "input_amp * sin(2*pi_val*freq_hz*time)"
    nl = f"""* transient cut={cutoff} k={k} f={freq} amp={amp}
.param sampling_rate={sr}
.param sim_oversample=8
.param cutoff_hz={cutoff}
.param resonance_k={k}
.param input_amp={amp}
.param freq_hz={freq}
.param settle_time={tsettle}
.param record_time={trecord}
.param total_time={{settle_time + record_time}}
.param gate_at={gate_at if gate_at is not None else 0}
.param cutoff_end_hz={{cutoff_hz}}
.param duration_s=1
.include "{CORE}"
BinL audio_in 0 V = {expr}
.tran {{Ts/sim_oversample}} {{total_time}} 0 {{Ts/sim_oversample}}
.control
set out_path="{name}"
set filetype=ascii
set wr_singlescale
run
linearize v(out)
setplot tran1
wrdata $out_path v(out)
quit
.endc
.end
"""
    run(nl, name.replace('.csv',''))
    d = read_csv(name)
    t = d[:,0]; v = d[:,1]
    return t, v

def thd_fft(t, v, freq, ncycles=4, half_bins=2):
    """THD par DFT brut sur un segment de ncycles cycles exacts de `freq`.
    Retourne (thd%, H1_mV, [H2..H7 mV])."""
    # fenetre rectangulaire de exactement ncycles periodes, finissant a t[-1]
    # (un nombre entier de cycles du fondamental -> DFT propre, pas de leakage)
    # NB: le vecteur temps ngspice n'est PAS uniforme (1er pas = pas de sim brut),
    # fs doit etre derive de la fenetre elle-meme.
    span = ncycles/freq
    sel = t >= (t[-1]-span)
    ts = t[sel]
    vs = v[sel] - v[sel].mean()
    N = len(vs)
    fs = (N-1)/(ts[-1]-ts[0])
    spec = np.fft.rfft(vs)            # fenetre rectangulaire (cycles entiers)
    mag = np.abs(spec)/(N/2)
    freqs = np.fft.rfftfreq(N, 1/fs)
    df = freqs[1]-freqs[0]
    def band(f, w=half_bins):
        i = int(round(f/df)); a=max(0,i-w); b=min(N-1,i+w+1)
        return float(np.sqrt((mag[a:b]**2).sum()))
    H1 = band(freq)
    harm = [band(freq*h) for h in range(2,8)]
    H2_7 = float(np.sqrt(sum(x**2 for x in harm)))
    thd = 100*H2_7/H1 if H1>0 else 0.0
    return thd, H1*1000, [x*1000 for x in harm]

# =====================================================================
def main():
    print("=== 1. Reponse en frequence: suivi du cutoff ===")
    cut = {}
    for c in [300, 1000, 3000]:
        f, m = ac_response(c, 0, f'ac_cut{c}.csv'); cut[c]=(f,m)
        np.savetxt(os.path.join(RES,f'freq_cut{c}.csv'), np.column_stack([f,m]), delimiter=',')
        print(f"  cutoff={c} Hz OK")
    fig,ax=plt.subplots(figsize=(9,5))
    for c,(f,m) in cut.items(): ax.semilogx(f,m,label=f'cutoff={c} Hz')
    ax.set_xlabel('Frequence (Hz)'); ax.set_ylabel('Gain (dB)')
    ax.set_title('Moog Ladder — suivi du cutoff (k=0)'); ax.grid(True,which='both',alpha=0.3); ax.legend(); ax.axhline(-3,color='r',ls=':',alpha=0.5)
    fig.tight_layout(); fig.savefig(os.path.join(RES,'freq_cutoff_tracking.png'),dpi=110); plt.close(fig)
    print("  -> results/freq_cutoff_tracking.png")

    print("=== 2. Resonance: evolution du pic (k) ===")
    res={}
    for k in [0,1.0,2.0,3.0,3.6,3.9]:
        f,m = ac_response(1000,k,f'ac_k{k}.csv'); res[k]=(f,m)
        np.savetxt(os.path.join(RES,f'resonance_k{k}.csv'), np.column_stack([f,m]), delimiter=',')
        print(f"  k={k} -> pic = {m.max():.1f} dB")
    fig,ax=plt.subplots(figsize=(9,5))
    for k,(f,m) in res.items(): ax.semilogx(f,m,label=f'k={k}')
    ax.set_xlabel('Frequence (Hz)'); ax.set_ylabel('Gain (dB)')
    ax.set_title('Moog Ladder — resonance (cutoff=1 kHz)'); ax.grid(True,which='both',alpha=0.3); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(RES,'resonance_sweep.png'),dpi=110); plt.close(fig)
    print("  -> results/resonance_sweep.png")

    print("=== 3. Auto-oscillation (excite 1570 Hz puis coupure, k=4.3) ===")
    t,v = transient(1000,4.3,1570,1.0,0.5,0.3,'selfosc.csv',gated=True,gate_at=0.5)
    np.savetxt(os.path.join(RES,'selfosc.csv'),np.column_stack([t,v]),delimiter=',')
    obs=t>=0.62; seg=v[obs]-np.mean(v[obs]); segt=t[obs]
    N=len(seg); fs=(N-1)/(segt[-1]-segt[0])
    spec=np.fft.rfft(seg*np.hanning(N)); mag=np.abs(spec); fr=np.fft.rfftfreq(N,1/fs)
    mf=fr>100; f_osc=fr[mf][np.argmax(mag[mf])]; amp_osc=(seg.max()-seg.min())/2
    print(f"  auto-osc: f={f_osc:.1f} Hz, amp={amp_osc*1000:.1f} mV")
    fig,ax=plt.subplots(figsize=(9,4))
    i0=np.searchsorted(t,0.42)
    ax.plot(t[i0:]*1000,v[i0:]*1000,lw=0.5); ax.axvline(500,color='r',ls=':',alpha=0.5)
    ax.set_xlabel('Temps (ms)'); ax.set_ylabel('Sortie (mV)')
    ax.set_title(f'Moog Ladder — auto-oscillation (k=4.3, coupure a 500 ms, f~{f_osc:.0f} Hz)'); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(RES,'self_oscillation.png'),dpi=110); plt.close(fig)
    print("  -> results/self_oscillation.png")

    print("=== 4. THD (sinus stable k=0, cutoff=1k, f=200 Hz) ===")
    td={}
    for amp in [0.005,0.02,0.05,0.1,0.2,0.4]:
        t,v = transient(1000,0.0,200,amp,0.05,0.02,f'thd_{int(amp*1000)}m.csv')
        thd,H1,harm = thd_fft(t,v,200,ncycles=4)
        td[amp]=(thd,H1,harm)
        print(f"  amp={amp*1000:6.1f} mV -> H1={H1:.3f} mV  THD={thd:.4f} %")
    amps=list(td.keys()); thds=[td[a][0] for a in amps]
    fig,ax=plt.subplots(figsize=(8,5))
    ax.semilogy([a*1000 for a in amps],thds,'o-')
    ax.set_xlabel('Amplitude entree (mV)'); ax.set_ylabel('THD (%)')
    ax.set_title('Moog Ladder — THD vs amplitude (k=0, cutoff=1 kHz, f=200 Hz)'); ax.grid(True,which='both',alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(RES,'thd_vs_amp.png'),dpi=110); plt.close(fig)
    print("  -> results/thd_vs_amp.png")
    print("\n=== DONE ladder ===")

if __name__=='__main__':
    main()
