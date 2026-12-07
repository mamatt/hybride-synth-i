#!/usr/bin/env python3
"""Harnais de simulation ngspice — VCA discret (paire diff. MMBT3904, queue = enveloppe).
1. Gain vs enveloppe (AC 1 kHz)  2. THD vs amplitude d'entree  3. Bruit (.noise)
4. Transitoire : saut d'enveloppe (gain qui suit l'envelope)
"""
import os, subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

DIR = os.path.dirname(os.path.abspath(__file__))
NGSPICE = os.path.join(DIR, '..', 'ngspice')
RES = os.path.join(DIR, 'results')
os.makedirs(RES, exist_ok=True)

def run(nl, tag, timeout=300):
    path = os.path.join(DIR, f'_run_{tag}.cir')
    with open(path, 'w') as f:
        f.write(nl)
    r = subprocess.run([NGSPICE, path], cwd=DIR, capture_output=True, text=True, timeout=timeout)
    if 'ERROR' in r.stdout or 'fatal' in r.stdout.lower():
        print(f"  !! ngspice error sur {tag}:\n{r.stdout[-900:]}")
    return r

def read_csv(name):
    return np.atleast_2d(np.loadtxt(os.path.join(DIR, name)))

def read_tr(name, n_sigs):
    """Lire un CSV wrdata TRANSITOIRE de ce build ngspice.
    Quirk verifie empiriquement : pour `wrdata f time s1 s2 ... sn`
    le layout ascii est [time, time, time, s1, time, s2, time, s3, ...]
    (une colonne time dupliquee avant chaque signal).
    -> time = col 0 ; signal i (0-indexe) = col 2*i+3.
    """
    d = np.loadtxt(os.path.join(DIR, name))
    t = d[:,0]
    sigs = [d[:, 2*i+3] for i in range(n_sigs)]
    return t, (sigs[0] if n_sigs==1 else sigs)

# ---- 1. Gain vs enveloppe (AC, 1 kHz, AC 1V) ----
def ac_gain(ienv_ua, name):
    nl = f"""* vca ac gain ienv={ienv_ua}ua
.param I_env={ienv_ua}u
.include "vca.cir"
X1 sig vout vca_cell
Vsig sig 0 DC 0 AC 1
.ac lin 1 1k 1k
.control
set filetype=ascii
run
wrdata {name} v(vout)
quit
.endc
.end
"""
    run(nl, name.replace('.csv',''))
    d = read_csv(name)
    return 20*np.log10(np.hypot(d[0,1], d[0,2]))   # dB a 1 kHz

# ---- 2. THD vs amplitude d'entree (I_env=1mA, f=1kHz) ----
def thd_vca(amp_mV, name):
    # I_env=1mA constant (param global). Le .tran part d'un point DC correct
    # (bases biaisees a 0V, ecom a -0.65V, c1 a ~3.9V).
    nl = f"""* vca thd amp={amp_mV}mV
.param I_env=1m
.include "vca.cir"
X1 sig vout vca_cell
Bsig sig 0 V = {amp_mV/1000.0}*sin(2*pi*1000*time)
.tran 2.6u 0.1 0 2.6u
.control
set filetype=ascii
run
wrdata {name} time v(x1.c1)
quit
.endc
.end
"""
    run(nl, name.replace('.csv',''))
    t, v = read_tr(name, 1)
    # derniere fenetre de 4 cycles exacts (fenetre rectangulaire)
    span = 4/1000.0
    sel = t >= (t[-1]-span)
    ts = t[sel]; vs = v[sel]-v[sel].mean(); N = len(vs)
    fs = (N-1)/(ts[-1]-ts[0])
    spec = np.fft.rfft(vs); mag = np.abs(spec)/(N/2)
    freqs = np.fft.rfftfreq(N, 1/fs); df = freqs[1]-freqs[0]
    def band(f, w=2):
        i = int(round(f/df)); a=max(0,i-w); b=min(N-1,i+w+1)
        return float(np.sqrt((mag[a:b]**2).sum()))
    H1 = band(1000); harm = [band(1000*h) for h in range(2,8)]
    thd = 100*np.sqrt(sum(x**2 for x in harm))/H1 if H1>0 else 0
    return thd, H1*1000

# ---- 3. Bruit — estimation analytique (ce build ngspice n'expose pas les vecteurs .noise) ----
# Bruit REFERE ENTREE de la cellule VCA (paire diff, sortie mono):
#   en^2 = 4.kT.(Rsig + rbb)   [thermique de la resistance source + resistance de base]
#        + 4.kT/gm_pair        [bruit de courant BJT reporte a l'entree]
# ou gm_pair (transconductance differentielle) = I_env / VT.
# Estimation standard BJT (Sedra/Smith) ; 1/f neglige en bande audio (corner de quelques Hz).
def noise_analytic(ienv_A, rsig=100.0, rbb=150.0, T=300.0):
    k_B = 1.38e-23
    q = 1.602e-19
    VT = k_B*T/q
    gm_pair = ienv_A/VT
    en_res2 = 4*k_B*T*(rsig + rbb)     # thermique source + base
    en_bjt2 = 4*k_B*T/gm_pair          # bruit de courant BJT reporte entree
    en_ref = np.sqrt(en_res2 + en_bjt2)
    bw = 20000.0 - 20.0
    n_int = en_ref*np.sqrt(bw)          # bruit integre 20 Hz - 20 kHz (blanc)
    return dict(gain_note="voir 1", en_ref=en_ref,
                en_ref_nv=1e9*en_ref, n_int=n_int, n_int_uv=1e6*n_int,
                f1_over_f_note="corner 1/f ~ quelques Hz (nf=1.1, kf=2e-16)")

# ---- 4. Transitoire : saut d'enveloppe (circuit inline, source de courant dependante du temps) ----
def env_ramp(name):
    # Topologie equilibree (2 bases meme bias DC) = identique a vca.cir,
    # sauf courant de queue dependant du temps : 50uA puis saut a 500uA a t=50ms.
    # Le gain (sortie c1) doit suivre le saut -> ratio ~10x.
    nl = f"""* vca env step (inline, equilibre)
Vpp vpp 0 DC 5
Vnn vnn 0 DC -5
.model mmbt3904 npn (is=1.4e-14 bf=250 vaf=100 cje=4e-12 mje=0.333 cjc=2e-12 mjc=0.333 tr=20n tf=0.53n xti=3 kf=2e-16 af=1.5 nf=1.1)
Q1 c1 binp ecom mmbt3904
Q2 c2 binm ecom mmbt3904
Rc1 vpp c1 2.2k
Rc2 vpp c2 2.2k
BIe ecom vnn I = {{(50e-6 + 450e-6*ternary_fcn(time>0.05, 1, 0))*(1-exp(-time/0.2m))}}
Rv1 vpp vbias 41k
Rv2 vbias 0 10k
Rb1 binp vbias 100k
Cin sig b1s 10u
Rsig b1s binp 100
Rb2 binm vbias 100k
Cin2 binm 0 10u
Cout c1 vout 10u
Rload vout 0 10k
.param pi_val=3.141592653589793
Bsig sig 0 V = 0.05*sin(2*pi_val*100*time)
.tran 2.6u 0.3 0 2.6u
.control
set filetype=ascii
run
wrdata {name} time v(c1)
quit
.endc
.end
"""
    run(nl, name.replace('.csv',''))
    t, v = read_tr(name, 1)
    return t, v

def main():
    print("=== 1. VCA gain vs enveloppe (AC 1 kHz) ===")
    gains = {}
    for ienv_ua in [50, 100, 200, 500, 1000]:
        g = ac_gain(ienv_ua, f'vca_gain_{ienv_ua}.csv')
        gains[ienv_ua] = g
        print(f"  I_env={ienv_ua:5d} uA -> gain = {g:6.2f} dB")
    fig, ax = plt.subplots(figsize=(8,5))
    ax.semilogx(list(gains.keys()), list(gains.values()), 'o-')
    ax.set_xlabel("Courant d'enveloppe I_env (uA)"); ax.set_ylabel('Gain (dB)')
    ax.set_title('VCA discret — gain vs enveloppe (1 kHz)'); ax.grid(True, which='both', alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(RES,'vca_gain_vs_env.png'), dpi=110); plt.close(fig)
    print("  -> results/vca_gain_vs_env.png")

    print("=== 2. VCA THD vs amplitude d'entree (I_env=1 mA, 1 kHz) ===")
    td = {}
    for amp_mV in [10, 25, 50, 100, 200]:
        thd, H1 = thd_vca(amp_mV, f'vca_thd_{amp_mV}.csv')
        td[amp_mV] = (thd, H1)
        print(f"  amp={amp_mV:4d} mV -> H1={H1:7.2f} mV  THD={thd:6.3f} %")
    fig, ax = plt.subplots(figsize=(8,5))
    ax.semilogy(list(td.keys()), [td[a][0] for a in td], 'o-')
    ax.set_xlabel("Amplitude d'entree (mV)"); ax.set_ylabel('THD (%)')
    ax.set_title("VCA discret — THD vs amplitude (I_env=1 mA, 1 kHz)"); ax.grid(True, which='both', alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(RES,'vca_thd_vs_amp.png'), dpi=110); plt.close(fig)
    print("  -> results/vca_thd_vs_amp.png")

    print("=== 3. VCA bruit (estimation analytique, I_env=1 mA) ===")
    nz = noise_analytic(1e-3)
    Glin = 10**(gains[1000]/20)
    print(f"  gain (mesure 1 kHz) = {gains[1000]:.1f} dB")
    print(f"  bruit refere entree = {nz['en_ref_nv']:.2f} nV/sqrt(Hz)")
    print(f"  bruit integre 20Hz-20kHz (refere entree) = {nz['n_int_uv']:.2f} uVrms")
    print(f"  -> bruit integre en SORTIE (x gain) = {nz['n_int_uv']*Glin:.2f} uVrms")
    print(f"  note 1/f : {nz['f1_over_f_note']}")

    print("=== 4. VCA saut d'enveloppe (50uA -> 500uA a t=50ms, tone 100Hz) ===")
    t, v = env_ramp('vca_envstep.csv')
    np.savetxt(os.path.join(RES,'vca_envstep.csv'), np.column_stack([t,v]), delimiter=',')
    # amplitude avant/apres
    m1 = (t>0.02)&(t<0.045); m2 = (t>0.08)&(t<0.15)
    a1 = (v[m1].max()-v[m1].min())/2; a2 = (v[m2].max()-v[m2].min())/2
    print(f"  amp avant = {a1*1000:6.2f} mV, amp apres = {a2*1000:6.2f} mV  (ratio {a2/a1:.1f}x, attendu 10x)")
    fig, ax = plt.subplots(figsize=(9,4))
    ax.plot(t*1000, v*1000, lw=0.5)
    ax.axvline(50, color='r', ls=':', alpha=0.5)
    ax.set_xlabel('Temps (ms)'); ax.set_ylabel('Sortie (mV)')
    ax.set_title('VCA discret — saut d\'enveloppe (50uA→500uA a 50 ms)'); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(RES,'vca_env_step.png'), dpi=110); plt.close(fig)
    print("  -> results/vca_env_step.png")
    print("\n=== DONE vca ===")

if __name__ == '__main__':
    main()
