import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

d = np.loadtxt('ac_resp.csv')
freq = d[:,0]
re = d[:,1]
im = d[:,2]
mag = np.sqrt(re**2 + im**2)
phase = np.degrees(np.arctan2(im, re))

fig, ax = plt.subplots(1, 2, figsize=(12,4))
ax[0].semilogx(freq, 20*np.log10(mag), 'b-')
ax[0].set_xlabel('Fréquence (Hz)')
ax[0].set_ylabel('Gain (dB)')
ax[0].set_title('Moog Ladder — réponse en amplitude (cutoff=1kHz, k=0)')
ax[0].grid(True, which='both', alpha=0.3)
ax[0].axhline(-3, color='r', ls=':', alpha=0.5)

ax[1].semilogx(freq, phase, 'g-')
ax[1].set_xlabel('Fréquence (Hz)')
ax[1].set_ylabel('Phase (deg)')
ax[1].set_title('Phase')
ax[1].grid(True, which='both', alpha=0.3)

plt.tight_layout()
plt.savefig('ac_resp.png', dpi=110)
print("OK -> ac_resp.png")
# -3dB crossing
from scipy.signal import argrelextrema
idx = np.where(mag < 1/np.sqrt(2))[0]
if len(idx):
    print(f"-3dB a f = {freq[idx[0]]:.1f} Hz (cutoff nominal 1000 Hz)")
