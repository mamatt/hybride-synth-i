#!/usr/bin/env python3
"""Harnais ngspice — Moog Ladder topologie HARDWARE ±5V (moog_ladder_hw_3904.cir).
Valide avant dessin : plage cutoff (reostat), plage resonance (pot), THD, auto-osc.
Coordonnees sim : -5V hw = 0V, +5V hw = 10V, GND hw = 5V.
"""
import os, subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

DIR = os.path.dirname(os.path.abspath(__file__))
NGSPICE = os.path.join(DIR, '..', 'ngspice')
CORE = 'moog_ladder_hw_3904.cir'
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

def base_params():
    return """.param sampling_rate=48000
"""

def ac(r_pot_cutoff, r_pot_res, name, fmin=20, fmax=20000, dec=30):
    nl = f"""* ac hw cut_pot={r_pot_cutoff} res_pot={r_pot_res}
{base_params()}.param r_pot_cutoff={r_pot_cutoff}
.param r_pot_res={r_pot_res}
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

def find_cut3db(f, m):
    """Frequence ou |H| passe sous -3 dB (bord passe-bas)."""
    i = np.argmax(m < -3.0)
    if i == 0 or i == len(f)-1: return None
    return float(np.interp(-3.0, m[i-1:i+1][::-1], f[i-1:i+1]))

def op(name):
    # .op non fiable sur BJT dans ce build (quirk 4) -> court .tran, dernier echantillon
    nl = f"""* op point hardware (via tran 20 ms)
{base_params()}.param r_pot_cutoff=5000
.param r_pot_res=5000
.include "{CORE}"
Vdc audio_in 0 DC 0
.tran 10u 0.02 0 10u
.control
set out_path="{name}"
set filetype=ascii
run
wrdata $out_path v(b_s4) v(b_s3) v(b_s2) v(b_s1) v(b_s5) v(tail) v(s4_l) v(s4_r) v(s1_l) v(e13) v(c13) v(wiper) v(b15) v(e15) v(out_l) v(out_r) v(out)
quit
.endc
.end
"""
    run(nl, name.replace('.csv',''))
    d = read_csv(name)
    # Dernier echantillon du tran (point de convergence DC).
    # Format wrdata ascii multi-signaux : [t, s1, t, s2, t, s3, ...] -> row[1::2]
    row = d[-1]
    return list(row[1::2])

def thd_fft(t, v, freq, ncycles=4, half_bins=2):
    span = ncycles/freq
    sel = t >= (t[-1]-span)
    ts = t[sel]; vs = v[sel] - v[sel].mean()
    N = len(vs); fs = (N-1)/(ts[-1]-ts[0])
    mag = np.abs(np.fft.rfft(vs))/(N/2)
    freqs = np.fft.rfftfreq(N, 1/fs)
    df = freqs[1]-freqs[0]
    def band(f, w=half_bins):
        i = int(round(f/df)); a=max(0,i-w); b=min(N-1,i+w+1)
        return float(np.sqrt((mag[a:b]**2).sum()))
    H1 = band(freq)
    harm = [band(freq*h) for h in range(2,8)]
    thd = 100*float(np.sqrt(sum(x**2 for x in harm)))/H1 if H1>0 else 0.0
    return thd, H1*1000

def transient(cutoff_i, r_pot_cutoff, r_pot_res, freq, amp, tsettle, trecord, name, gated=False, gate_at=None, sr=96000):
    total = tsettle + trecord
    if gated:
        expr = (f"input_amp * sin(2*pi_val*freq_hz*time)"
                f" * ternary_fcn(time < gate_at, 1, ternary_fcn(time < gate_at+1e-6, 1-(time-gate_at)/1e-6, 0))")
    else:
        expr = "input_amp * sin(2*pi_val*freq_hz*time)"
    nl = f"""* transient hw
.param sampling_rate={sr}
.param sim_oversample=8
.param input_amp={amp}
.param freq_hz={freq}
.param settle_time={tsettle}
.param record_time={trecord}
.param total_time={{settle_time + record_time}}
.param gate_at={gate_at if gate_at is not None else 0}
.param r_pot_cutoff={r_pot_cutoff}
.param r_pot_res={r_pot_res}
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
    return d[:,0], d[:,1]

def main():
    print("=== 0. Point de fonctionnement DC (pots a mi-course) ===")
    nodes = ['b_s4','b_s3','b_s2','b_s1','b_s5','tail','s4_l','s4_r','s1_l','e13','c13','wiper','b15','e15','out_l','out_r','out']
    vals = op('op')
    for n, v in zip(nodes, vals):
        print(f"  {n:6s} = {v:+.3f} V sim = {v-5:+.3f} V hw")

    print("\n=== 1. Plage cutoff (reostat, resonance min) ===")
    cut = {}
    for rp in [0, 10000]:
        f, m = ac(rp, 10000, f'hw_cut_pot{rp}.csv')
        fc = find_cut3db(f, m)
        cut[rp] = (f, m, fc)
        np.savetxt(os.path.join(RES, f'hw_cut_pot{rp}.csv'), np.column_stack([f,m]), delimiter=',')
        print(f"  pot={rp:5d} ohm -> fc(-3dB) = {fc if fc else 'N/A':>8}")

    print("\n=== 2. Plage resonance (cutoff au milieu, pot res min/mid/max) ===")
    res = {}
    for rp in [10000, 6000, 0]:
        f, m = ac(5000, rp, f'hw_res_pot{rp}.csv')
        res[rp] = (f, m)
        np.savetxt(os.path.join(RES, f'hw_res_pot{rp}.csv'), np.column_stack([f,m]), delimiter=',')
        i = np.argmax(m)
        print(f"  pot={rp:5d} ohm -> pic = {m.max():+.1f} dB a {f[i]:.0f} Hz")

    print("\n=== 3. THD (sinus 200 Hz, cutoff milieu, res min, k=0 equiv) ===")
    for amp in [0.005, 0.02, 0.05, 0.1, 0.2, 0.4]:
        t, v = transient(None, 5000, 10000, 200, amp, 0.05, 0.02, f'hw_thd_{int(amp*1000)}m.csv')
        thd, H1 = thd_fft(t, v, 200)
        print(f"  amp={amp*1000:6.1f} mV -> H1={H1:.3f} mV  THD={thd:.4f} %")

    print("\n=== 4. Auto-oscillation a resonance max (excite puis coupure) ===")
    t, v = transient(None, 5000, 0, 1500, 1.0, 0.5, 0.3, 'hw_selfosc.csv', gated=True, gate_at=0.5)
    np.savetxt(os.path.join(RES, 'hw_selfosc.csv'), np.column_stack([t,v]), delimiter=',')
    obs = t >= 0.62
    seg = v[obs] - np.mean(v[obs]); segt = t[obs]
    N = len(seg); fs = (N-1)/(segt[-1]-segt[0])
    spec = np.abs(np.fft.rfft(seg*np.hanning(N))); fr = np.fft.rfftfreq(N, 1/fs)
    mf = fr > 100
    f_osc = fr[mf][np.argmax(spec[mf])]; amp_osc = (seg.max()-seg.min())/2
    print(f"  auto-osc: f={f_osc:.1f} Hz, amp={amp_osc*1000:.1f} mV (pk)")

    print("\n=== DONE ladder HW ===")

if __name__ == '__main__':
    main()
