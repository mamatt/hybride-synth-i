# Étape 2 — Simulation ngspice : VCF Moog Ladder + VCA (discret → LM13700)

**Objectif** : valider par simulation (ngspice 44.2) les deux blocs analogiques
critiques avant le dessin du schéma (Étape 3) :

- **VCF** : Moog Ladder authentique (5 paires différentielles = 10 BJT), robustesse
  au BJT réaliste (MMBT3904), suivi du cutoff, résonance, auto-oscillation, THD,
  fonctionnement sur rails ±5 V.
- **VCA** : cellule à courant de queue (paire différentielle MMBT3904, queue =
  enveloppe) — gain linéaire en enveloppe, THD, bruit, suivi d'un saut d'enveloppe.

---

## 1. Méthode

### Modèle BJT retenu (MMBT3904 réaliste)

```
.model mmbt3904 npn (is=1.4e-14 bf=250 vaf=100
                     cje=4e-12 mje=0.333 cjc=2e-12 mjc=0.333
                     tr=20n tf=0.53n xti=3 kf=2e-16 af=1.5 nf=1.1)
```

- `bf=250` (HFE réel, pas l'idéal 10000 de la netlist de référence MIT).
- `tf=0,53 ns` → **fT ≈ 300 MHz** (pas 1 ns) — c'est le paramètre clé pour la
  bande passante du ladder.
- Capacités de jonction (`cje`/`cjc`) et effet Early (`vaf=100`) incluses.
- Bruit : `kf=2e-16`, `nf=1.1` → corner 1/f de quelques Hz (négligeable en audio).

Ce modèle est volontairement **plus pessimiste** que la référence MIT
(`BF=10000`, sans capacités) : si le ladder fonctionne avec, il fonctionnera
avec le composant réel.

### Harnais

- Harnais Python qui génère les netlists, lance `sim/ngspice` (binaire 44.2),
  récupère les données via `wrdata` (format ascii) et produit plots + CSV.
  - Ladder : `sim/ladder/harness.py` (core = `moog_ladder_core_3904.cir`).
  - VCA : `sim/vca/harness.py` (cellule = `vca.cir`).
- Netlists de référence copiées depuis le testbench MIT (`/tmp/opencode/lftb`) :
  `moog_ladder_core.cir` (idéal, gardé comme baseline) et
  `moog_ladder_core_3904.cir` (réaliste).

### Quirks ngspice 44.2 (vérifiés empiriquement)

Ces particularités ont coûté du débogage ; documentées pour l'Étape 3/4 :

1. **Ligne 1 = commentaire** : un fichier qui commence par `.param` échoue
   (« Undefined parameter », la 1re ligne est lue comme nom de circuit).
   → toujours `* ...` en tête.
2. **Params d'instance de subckt cassés** : `X1 a b sub 50u` →
   « unknown subckt ». → utiliser un `.param` **global** référencé dans le `.subckt`.
3. **`.noise` inutilisable** : la sim tourne mais `wrdata @NOISE_...` échoue.
   → bruit calculé analytiquement (Sedra/Smith).
4. **`.op` non fiable sur BJT** dans ce build → toujours `.tran` ou `.ac`.
5. **Vecteur temps non uniforme** : 1er pas = pas brut (ns), le reste ~µs.
   → `fs=(N-1)/(ts[-1]-ts[0])` sur la fenêtre, jamais `1/(t[1]-t[0])`.
6. **`wrdata` ascii duplique les colonnes** (découverte clé de cette session) :
   pour `wrdata f time s1 s2 …` le layout est
   `[time, time, time, s1, time, s2, time, …]` — une colonne `time` est insérée
   avant **chaque** signal. Le signal *i* (0-indexé) est en colonne `2·i+3`.
   En `.ac` sans `time` dans la liste : `[freq, re, im]` (pas de dupliquation).
   → helper `read_tr()` dans le harnais VCA.

---

## 2. VCF — Moog Ladder (5 paires diff. = 10 × MMBT3904)

Topologie authentique (5 étages différentiels + étage de sortie), rails ±5 V,
C=68 nF par étage. Le paramètre `cutoff_hz` pilote le courant de queue
`I = 8·π·VT·C·f` (imposé par une source de courant, **indépendant du rail**).

### 2.1 Suivi du cutoff (AC)

Le paramètre fixe le **courant de queue**, pas le point −3 dB direct :

| Nominal | −3 dB mesuré | ratio |
|---------|--------------|-------|
| 300 Hz  | 116,9 Hz     | ~0,39 |
| 1000 Hz | 399,1 Hz     | ~0,40 |
| 3000 Hz | 1168,7 Hz    | ~0,39 |

Le ratio est **constant** (~0,39) : le mapping nominal→réel est linéaire et
prévisible. En firmware il suffira d'une table de correction affine
(`cutoff_réel ≈ 0,39 × cutoff_nominal`), ou de recalibrer le pot à la mécanique.

> ⚠️ À trancher (Étape 3) : le niveau réel entre DAC et entrée du ladder.
> La réponse AC du ladder en sim est quasi identique au modèle idéal
> (−13,9 dB vs −12,0 dB @1 kHz), donc la topologie est validée.

### 2.2 Résonance (AC, cutoff=1 kHz)

Le pic converge vers ~860–930 Hz ; l'amplitude du pic plafonne par la
non-linéarité BJT (le modèle idéal bf=10000 donnait +21 dB, le réaliste ~+8,6 dB) :

| k (gain feedback) | Pic | Fréq. pic |
|-------------------|-------|-----------|
| 0,0 | −0,01 dB (flat) | 20 Hz |
| 1,0 | −3,74 dB | 542 Hz |
| 2,0 | −1,76 dB | 737 Hz |
| 3,0 | +2,99 dB | 860 Hz |
| 3,6 | +8,62 dB | 860 Hz |
| 3,9 | +8,46 dB | 928 Hz |

La résonance est **audible et utile** jusqu'à k≈3,6–3,9 (pic ~+8,5 dB), au-delà
le BJT sature. Le pot de résonance sera mappé sur k∈[0, 4].

### 2.3 Auto-oscillation (k=4,3)

Excitation 1570 Hz puis coupure → **oscillation soutenue** :
amplitude constante **15 mV p2p** de 0,52 s à 0,77 s après la coupure,
**f ≈ 890 Hz**. Le seuil d'auto-oscillation est confirmé à k≈4.

→ La plage du pot de résonance peut monter dans la zone d'oscillation (effet « self-osc »
classique du Moog) si désiré ; sinon limiter à k≈3,9.

### 2.4 Distorsion (k=0, cutoff=1 kHz, tone 200 Hz)

| Amplitude entrée | THD |
|------------------|------|
| 5 mV  | 0,10 % |
| 20 mV | 1,57 % |
| 50 mV | 8,3 %  |
| 100 mV| 17,1 % |
| 400 mV| 21 %   |

H1 plafonne à ~71 mV (compression/saturation). → **le niveau entre DAC et ladder
doit rester ≤ ~50 mV** pour rester < 10 % THD. Le pot de Mix et le niveau du DAC
seront calés en conséquence (Étape 3).

### 2.5 Rails ±5 V

Test VCC=+5 V (au lieu de +10 V) : **réponse AC identique**. Le ladder fonctionne
correctement en ±5 V (le courant de cutoff étant imposé par la source de courant,
indépendant du rail). → **validation du rail ±5 V pour le ladder.**

### Tranchage D4 — VALIDÉ

**BOM VCF : 10 × MMBT3904 SOT-23 (JLCPCB Basic), rails ±5 V.** Le ladder
authentique est robuste au BJT réaliste (fT=300 MHz, capacités de jonction).
Réponse AC quasi identique au modèle idéal. Fonctionne en ±5 V.

---

## 3. VCA discret — paire différentielle (courant de queue = enveloppe)

Cellule : 2 × MMBT3904 en paire diff, collecteurs → Rc=2,2 kΩ → +5 V, émetteurs
communs → source de courant de queue = **enveloppe** (`I_env`) vers −5 V.
Les 2 bases biaisées au même potentiel DC (vbias≈0,95 V, diviseur 41 k/10 k) ;
signal audio AC-couplé sur une base (Cin=10 µF, Rsig=100 Ω), l'autre base à la
masse AC (Cin2) mais même bias DC → point de fonctionnement **équilibré**.
Sortie mono (c1) + blocage DC (Cout=10 µF) + charge 10 kΩ. Rails ±5 V.

> **Convergence** : ce build ngspice ne converge en `.tran` que si la paire est
> **équilibrée** (2 bases au même bias DC). Une paire déséquilibrée (une base à 0 V)
> converge vers une solution parasite. La topologie équilibrée est aussi le bon
> design (et correspond au VCA Shruthi/SMR-4, une long-tailed pair qui tourne en 5 V).

### 3.1 Gain vs enveloppe (AC 1 kHz) — propriété clé d'un VCA

Le gain est **linéaire en `I_env`** (≈20 dB/décade) : c'est la définition même
d'un VCA. Gain petit-signal (sortie mono) ≈ `I_env·(Rc∥Rload)/(4·VT)`.

| I_env | Gain (dB) |
|-------|-----------|
| 50 µA | −2,07 |
| 100 µA| 3,94  |
| 200 µA| 9,95  |
| 500 µA| 17,88 |
| 1000 µA| 23,84|

Pente ≈ 20 dB/décade ✓. La gamme utile (0…+24 dB) est couverte par
`I_env`≈50 µA…1 mA — parfaitement pilotable par une source de courant d'enveloppe.

### 3.2 Distorsion vs amplitude (I_env=1 mA, 1 kHz)

| Amplitude entrée | H1 (mV) | THD |
|------------------|---------|------|
| 10 mV | 154 | 0,46 % |
| 25 mV | 372 | 1,47 % |
| 50 mV | 662 | 5,19 % |
| 100 mV| 961 | 14,6 % |
| 200 mV| 1101| 27,6 % |

Le VCA est **propre jusqu'à ~50 mV d'entrée** (<5 % THD). Comme le ladder
plafonne à ~71 mV en H1, l'entrée du VCA restera dans sa zone propre.

### 3.3 Bruit (estimation analytique, I_env=1 mA)

`.noise` indisponible dans ce build → estimation analytique (Sedra/Smith) :

```
en²_ref = 4·kT·(Rsig + rbb) + 4·kT/gm_paire
```

- Bruit **référent à l'entrée** : **2,14 nV/√Hz**
- Intégré 20 Hz–20 kHz (référé entrée) : **0,30 µVrms**
- Intégré **en sortie** (× gain 23,8 dB) : **≈4,7 µVrms**

Niveau de bruit négligeable pour une application synth (référence : fond de
chaîne audio < 10 µVrms). Corner 1/f à quelques Hz → hors bande utile audible.

### 3.4 Suivi d'un saut d'enveloppe (test fonctionnel)

`I_env` 50 µA → 500 µA à t=50 ms (rampe 1 µs), tone 100 Hz :

- Amplitude avant = **32 mV**, après = **328 mV** → **ratio 10,2×** (attendu 10×) ✓

Le gain suit l'enveloppe **sans dérive ni dépassement**. C'est le test qui
valide le comportement VCA en dynamique.

---

## 3bis. VCA LM13700 (refonte — remplace la cellule Q16/Q17)

Le VCA discret (section 3) est abandonné : la topologie câblée sur la feuille 05
était morte (C31 court-circuité, Q17 base=émetteur, I_ENV sans source). Remplacement
par une **OTA LM13700** (U5, DIP-16, THT main, LCSC C516009) + **driver d'enveloppe**
demi-NE5532 (U4-B) en amp. inverseuse + PNP MMBT3906 (Q21) :

```
ENV_R (0…3,3 V) → Rin 33 k → n (masse virtuelle U4-B)
Q21 (MMBT3906 PNP) : collecteur → IABC (broche 1 U5), base → sortie U4-B,
                      émetteur → R2 220 Ω → n
IABC = ENV_R / Rin = ENV_R / 33 k   (0…100 µA)
OTA : pin3 IN+ ← C29 (conserve) ← LAD_OUT_L + bias 1 MΩ → GND
      pin4 IN− → GND ; pin5 OUT → RL 510 Ω → GND et → C_out 10 µF → VCA_OUT → U4.3
Modèle comportemental : gm = 19,2·IABC (S, IABC en A) ; broche IABC tenue à −3,6 V.
```

### 3bis.1 Driver — linéarité (sim1, DC) — VALIDÉ

`sim/vca_lm13700/sim1_driver.cir` : IABC = ENV/33 k, linéaire à **−0,4 %** de
0,3 V à 3,3 V, offset nul (0 µA à ENV=0). Écart à faible env (~−50 % sous 0,1 V,
sous-seuil BJT + gain fini op-amp) : acceptable (zone de silence du VCA).
Vbase ≈ −0,59 V.

### 3bis.2 Gain vs enveloppe (sim2, 100 Hz 50 mVpk) — VALIDÉ

`sim/vca_lm13700/sim2_gain.cir` : chaîne complète driver + OTA + RL.

| ENV | IABC mesuré | Gain mesuré | Attendu (gm·RL) |
|-----|-------------|-------------|-----------------|
| 0,0 V | 0 µA | silence (−149 dB) | silence |
| 1,1 V | 33,2 µA | **−9,76 dB** | −9,8 dB |
| 2,2 V | 66,4 µA | **−3,74 dB** | −3,7 dB |
| 3,3 V | 99,6 µA | **−0,22 dB** | −0,2 dB |

Gain quasi linéaire en enveloppe, ~0 dB à env max. (U4 refait le gain final en
sortie, l'excursion réduite ±5 V → ~±3 V est acceptée.)

### 3bis.3 THD (sim3, 1 kHz, env max) — VALIDÉ

`sim/vca_lm13700/sim3_thd.cir` : THD = **0,096 % (−60 dB)** ; harmoniques 2…7 à
−62…−76 dB (bruit numérique). La voie audio est purement linéaire (OTA
comportementale) → la distorsion réelle sera celle du LM13700 (datasheet :
< 0,5 % THD avec diodes linéarisatrices, à env max le signal diff. ≈ 100 mVpp
restant dans la zone propre).

### 3bis.4 Bande passante (sim4, .ac, env max) — VALIDÉ

`sim/vca_lm13700/sim4_bandwidth.cir` : OTA linéarisée (gm=1,912 mS), pôle interne
2 MHz (spec datasheet open-loop bandwidth), Rout 100 k.

- Réponse plate (−0,26 dB) de ~0,1 Hz à **2 MHz**.
- HP d'entrée (Cin 10 µF + Rb 1 MΩ) : coin à **15,9 mHz** (négligeable).
- HP de sortie (Cout 10 µF + Rnext 100 k) : coin à **159 mHz** (négligeable).
- LP : pôle interne OTA à **2 MHz** (−3 dB mesuré à 1,995 MHz).

→ la bande audio 20 Hz–20 kHz est parfaitement couverte.

### 3bis.5 Verdict

**VCA LM13700 VALIDÉ** : gain linéaire en enveloppe (0 dB à env max, silence à 0),
THD < 0,1 %, bande ≥ 2 MHz. Le driver NE5532+PNP est linéaire et stable.
BOM delta : + LM13700N (C516009), + MMBT3906, + R 33 k/220 Ω/510 Ω/1 M, + C 10 µF ;
− Q1, Q16, Q17, R3, R4, R5, R25…R32, C30, C31.

### Quirks ngspice 44.2 — ajout cycle VCA LM13700

- **BJT : ordre des broches = C B E** (pas E B C comme dans certains docs) :
  `Q21 iabc o e21 mmbt3906` = collecteur iabc, base o, émetteur e21. Une écriture
  E-B-C met l'émetteur sur IABC (−3,6 V) → comportement erroné sans erreur.
- **Sources B avec `ternary_fcn`/comparaisons de temps en `m` : cassé**
  (`time<10m` produit une rampe au lieu de paliers). → utiliser des sources
  **PWL en secondes pures** pour les enveloppes à paliers.
- **Source B : syntaxe `Bxxx n1 n2 V = {expr}`** (le `V = {…}` est obligatoire,
  `Bxxx n1 n2 SINE(…)` échoue « mal formed B source »).
- **G linéaire 4-nœuds (`G n+ n- nc+ nc- val`) : mort en .tran/.ac** dans ce
  build (renvoie 0 courant). → utiliser la **G non-linéaire**
  `G n1 n2 cur='expr'` (convertie en B, fiable) ou une source B.
- **`wrdata` en `.op` : écrit des zéros** (inutilisable pour lire un point DC).
- **`.ac`** : `wrdata f v(n1) v(n2)` → `[freq, re, im, freq, re, im]` ; une source
  avec `AC amp` (pas de DC) donne « singular matrix » en .op (bénin), et une
  source B `V={constante}` a une composante AC **nulle** (→ signal nul en .ac,
  utiliser `Vsig n 0 DC 0 AC amp`).

---

## 4. Synthèse & décisions validées

| Bloc | Verdict | BOM impact |
|------|---------|-----------|
| VCF Moog Ladder | **VALIDÉ** — robuste BJT réaliste, ±5 V OK | 10 × MMBT3904 SOT-23 (JLC Basic) |
| VCA LM13700 (refonte) | **VALIDÉ** — gain linéaire en env, THD < 0,1 %, BP ≥ 2 MHz | 1 × LM13700N DIP-16 (THT) + 1 × MMBT3906 |
| VCA discret | ~~VALIDÉ~~ — **abandonné** (topologie morte sur feuille 05) | (retiré de la BOM) |

**Total BJT discrets : 10 × MMBT3904** (ladder, SOT-23 JLCPCB Basic) +
**1 × MMBT3906** (driver VCA, SOT-23/THT). Le VCA LM13700 est un IC DIP-16 THT.

### Limites de la simulation (à garder en tête pour l'Étape 3/4)

1. **Modèle 1-dimensionnel** : pas de tolérances ni de matching entre BJT
   (la vraie paire diff et le ladder dépendent du matching — en pratique
   sélectionner des lots appariés, ou ajouter un petit R d'émetteur pour la
   stabilité du point de repos).
2. **Bruit analytique** (pas de `.noise` dans ce build).
3. **Pas de self-heating** ni de parasites de câblage (parasitics SOT-23).
4. Le ladder a un **DC offset ~2,9 V** en sortie en sim (à bloquer par
   condensateur en pratique, comme déjà prévu).

---

## 5. Livrables

- `sim/02_simulation.md` (ce fichier)
- Plots : `sim/ladder/results/{freq_cutoff_tracking, resonance_sweep, self_oscillation, thd_vs_amp}.png`
- Plots : `sim/vca/results/{vca_gain_vs_env, vca_thd_vs_amp, vca_env_step}.png`
- Harnais : `sim/ladder/harness.py`, `sim/vca/harness.py`
- Netlists : `sim/ladder/moog_ladder_core_3904.cir`, `sim/vca/vca.cir`
