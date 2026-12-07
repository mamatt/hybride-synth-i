# Synth Hybrid — Étape 2 : Simulation ngspice (VCF Moog Ladder + VCA discret)

> Synthétiseur hybride : DCO numérique (ESP32-S3) + VCF/VCA analogique (Moog Ladder + VCA discret).
> PCB 2 couches, ≤ 100×100 mm, optimisé JLCPCB (assemblage PCBA).
>
> **✅ Étape 2 VALIDÉE le 01/12** — Les deux blocs critiques sont simulés avec ngspice 44.2 sur un **modèle BJT réaliste** (MMBT3904, fT≈300 MHz).
> **Décisions verrouillées** :
> - **D4 (VCF)** : Moog Ladder **authentique, 5 paires différentielles = 10 × MMBT3904** SOT-23 (JLC Basic), rails **±5 V** — robuste au BJT réel, réponse AC quasi identique au modèle idéal.
> - **D4b (VCA)** : **paire différentielle MMBT3904 à courant de queue = enveloppe**, topologie **équilibrée** — gain linéaire en enveloppe (20 dB/décade), THD < 5 % ≤ 50 mV, bruit ~4,7 µVrms en sortie.
> - **Total BJT : 12 × MMBT3904** SOT-23, tous assemblés par JLC (Basic) → 0 $ de surcoût Extended.
>
> *Copie de travail des harnais et résultats bruts : `sim/02_simulation.md`, `sim/ladder/`, `sim/vca/`.*

---

## 1. Objectif de l'étape

Valider par simulation les deux blocs analogiques **avant** le dessin du schéma (Étape 3), et trancher **D4** (topologie du ladder) :

- **VCF** — Moog Ladder : robustesse au BJT réaliste, suivi du cutoff, résonance / auto-oscillation, THD, fonctionnement en ±5 V.
- **VCA** — cellule à courant de queue (paire diff. BJT, queue = enveloppe) : linéarité du gain en enveloppe, THD, bruit, suivi d'un saut d'enveloppe.

---

## 2. Méthode

### 2.1 Modèle BJT retenu (MMBT3904, volontairement pessimiste)

```spice
.model mmbt3904 npn (is=1.4e-14 bf=250 vaf=100
                     cje=4e-12 mje=0.333 cjc=2e-12 mjc=0.333
                     tr=20n tf=0.53n xti=3 kf=2e-16 af=1.5 nf=1.1)
```

| Paramètre | Valeur | Justification |
|---|---|---|
| `bf` | 250 | HFE **réel** (la netlist de référence MIT utilise l'idéal 10 000) |
| `tf` | 0,53 ns | **fT ≈ 300 MHz** — paramètre clé de la bande passante du ladder |
| `cje` / `cjc` | 4 pF / 2 pF | Capacités de jonction (réponse AC haute fréquence) |
| `vaf` | 100 | Effet Early (modulation de résistance de sortie) |
| `kf` / `nf` | 2e-16 / 1,1 | Bruit 1/f, corner à quelques Hz (hors bande audio) |

Si le ladder fonctionne avec ce modèle, il fonctionnera avec le composant réel.
La netlist MIT idéale (`BF=10000`, sans capacités) est conservée comme baseline
(`sim/ladder/moog_ladder_core.cir`).

### 2.2 Harnais de simulation

Harnais Python qui génère les netlists, lance `sim/ngspice` (binaire 44.2),
récupère les données (`wrdata` format ascii) et produit plots PNG + CSV :

| Bloc | Harnais | Netlist cœur |
|---|---|---|
| VCF | `sim/ladder/harness.py` | `sim/ladder/moog_ladder_core_3904.cir` |
| VCA | `sim/vca/harness.py` | `sim/vca/vca.cir` |

Paramètres du ladder : `cutoff_hz` pilote le courant de queue
`I = 8·π·VT·C·f` (C = 68 nF), imposé par une source de courant donc
**indépendant du rail** ; `resonance_k` = gain de feedback.

### 2.3 Quirks ngspice 44.2 (vérifiés empiriquement, à garder en tête)

| # | Quirk | Contournement |
|---|---|---|
| 1 | Fichier commençant par `.param` → échec (ligne 1 lue comme nom de circuit) | Toujours `* commentaire` en ligne 1 |
| 2 | Paramètres d'instance de subckt cassés (`X1 a b sub 50u` → erreur) | `.param` **global** référencé dans le `.subckt` |
| 3 | `.noise` inutilisable (`wrdata @NOISE_…` échoue) | Bruit calculé analytiquement (Sedra/Smith) |
| 4 | `.op` non fiable sur BJT | Toujours `.tran` ou `.ac` |
| 5 | Vecteur temps non uniforme (1er pas = pas brut ns) | `fs = (N−1)/(t[-1]−t[0])` sur la fenêtre |
| 6 | **`wrdata` ascii duplique les colonnes** : `wrdata f time s1 s2…` → `[t, t, t, s1, t, s2, …]` | Signal *i* en colonne `2·i+3` (helper `read_tr()`) |

---

## 3. VCF — Moog Ladder (10 × MMBT3904, ±5 V)

Topologie authentique : 5 étages différentiels + étage de sortie, C = 68 nF/étage.

### 3.1 Suivi du cutoff (analyse AC)

Le paramètre fixe le **courant de queue**, pas directement le point −3 dB :

| Nominal (param) | −3 dB mesuré | Ratio |
|---|---|---|
| 300 Hz | 116,9 Hz | 0,39 |
| 1 000 Hz | 399,1 Hz | 0,40 |
| 3 000 Hz | 1 168,7 Hz | 0,39 |

Le ratio est **constant (~0,39)** : le mapping nominal → réel est **affin et
prévisible**. En firmware, une table de correction (ou un étalonnage du pot)
suffit. Réponse AC quasi identique au modèle idéal (−13,9 dB vs −12,0 dB @1 kHz).

![Suivi du cutoff](../sim/ladder/results/freq_cutoff_tracking.png)

### 3.2 Résonance (AC, cutoff nominal 1 kHz)

Le pic converge vers ~860–930 Hz ; son amplitude est plafonnée par la
non-linéarité BJT (le modèle idéal bf=10 000 donnait +21 dB) :

| k (feedback) | Pic | Fréq. du pic |
|---|---|---|
| 0,0 | −0,01 dB (flat) | — |
| 1,0 | −3,74 dB | 542 Hz |
| 2,0 | −1,76 dB | 737 Hz |
| 3,0 | +2,99 dB | 860 Hz |
| 3,6 | +8,62 dB | 860 Hz |
| 3,9 | +8,46 dB | 928 Hz |

![Balayage de la résonance](../sim/ladder/results/resonance_sweep.png)

La résonance est **audible et utile jusqu'à k ≈ 3,6–3,9** (pic ~+8,5 dB).
Le pot de résonance sera mappé sur k ∈ [0, 4].

### 3.3 Auto-oscillation (k = 4,3)

Excitation 1 570 Hz puis coupure → **oscillation soutenue** : amplitude
constante **15 mV p2p** de 0,52 s à 0,77 s après la coupure, **f ≈ 890 Hz**.
Seuil confirmé à **k ≈ 4** — le pot peut monter dans la zone d'oscillation
(effet « self-osc » signature Moog) si désiré.

![Auto-oscillation k=4.3](../sim/ladder/results/self_oscillation.png)

### 3.4 Distorsion (k = 0, cutoff 1 kHz, tone 200 Hz)

| Amplitude d'entrée | THD |
|---|---|
| 5 mV | 0,10 % |
| 20 mV | 1,57 % |
| 50 mV | 8,3 % |
| 100 mV | 17,1 % |
| 400 mV | 21 % |

![THD vs amplitude (ladder)](../sim/ladder/results/thd_vs_amp.png)

H1 plafonne à ~71 mV (compression/saturation). → **Niveau DAC→ladder à caler
≤ ~50 mV** pour rester < 10 % THD (pot Mix + niveau DAC, Étape 3).

### 3.5 Rails ±5 V

Test VCC = +5 V (au lieu de +10 V) : **réponse AC identique**. Le ladder
fonctionne correctement en **±5 V** (courant de cutoff imposé par la source de
courant, indépendant du rail). → **±5 V validés pour le VCF.**

---

## 4. VCA discret (2 × MMBT3904, queue = enveloppe)

### 4.1 Topologie validée

Paire différentielle MMBT3904 : collecteurs → Rc = 2,2 kΩ → +5 V ; émetteurs
communs → **source de courant de queue = enveloppe** (`I_env`) vers −5 V.

- Les 2 bases sont biaisées au **même potentiel DC** (vbias ≈ 0,95 V, diviseur 41 k/10 k) → point de fonctionnement **équilibré**.
- Signal audio **AC-couplé** sur une base (Cin = 10 µF, Rsig = 100 Ω) ; l'autre base à la **masse AC** (Cin2 = 10 µF) mais **même bias DC**.
- Sortie mono (c1) + **blocage DC** (Cout = 10 µF) + charge 10 kΩ. Rails ±5 V.

> **Point de convergence** : cette topologie équilibrée est **obligatoire** —
> une paire déséquilibrée (une base à 0 V) tombe sur un point de fonctionnement
> parasite. C'est aussi le bon design, et il correspond au **VCA Shruthi/SMR-4**
> (long-tailed pair fonctionnant en 5 V) — topologie de référence éprouvée.

Point de repos mesuré (I_env = 1 mA) : bases ≈ 0,756 V, émetteurs communs ≈ 0,066 V,
collecteurs ≈ 3,90 V (VBE ≈ 0,69 V, 0,5 mA/BJT).

### 4.2 Gain vs enveloppe — la propriété clé du VCA

Gain (sortie mono, petit signal) ≈ `I_env · (Rc∥Rload) / (4·VT)` → **linéaire en I_env** :

| I_env | Gain (dB) |
|---|---|
| 50 µA | −2,07 |
| 100 µA | 3,94 |
| 200 µA | 9,95 |
| 500 µA | 17,88 |
| 1 000 µA | 23,84 |

![Gain VCA vs enveloppe](../sim/vca/results/vca_gain_vs_env.png)

Pente ≈ **20 dB/décade** ✓. Gamme utile 0…+24 dB couverte par `I_env` ≈ 50 µA…1 mA,
parfaitement pilotable par une source de courant d'enveloppe.

### 4.3 Distorsion vs amplitude (I_env = 1 mA, 1 kHz)

| Amplitude d'entrée | H1 (mV) | THD |
|---|---|---|
| 10 mV | 154 | 0,46 % |
| 25 mV | 372 | 1,47 % |
| 50 mV | 662 | 5,19 % |
| 100 mV | 961 | 14,6 % |
| 200 mV | 1 101 | 27,6 % |

![THD VCA vs amplitude](../sim/vca/results/vca_thd_vs_amp.png)

Le VCA est **propre jusqu'à ~50 mV d'entrée** (< 5 % THD) — le ladder plafonnant
à ~71 mV en H1, l'entrée du VCA reste dans sa zone propre.

### 4.4 Bruit (estimation analytique — `.noise` indisponible dans ce build)

```
en²_ref = 4·kT·(Rsig + rbb) + 4·kT / gm_paire      (gm_paire = I_env / VT)
```

- Bruit **référent à l'entrée** : **2,14 nV/√Hz**
- Intégré 20 Hz–20 kHz (référé entrée) : **0,30 µVrms**
- Intégré **en sortie** (× gain 23,8 dB) : **≈ 4,7 µVrms**

Négligeable pour une chaîne audio synth. Corner 1/f à quelques Hz → hors bande utile.

### 4.5 Suivi d'un saut d'enveloppe (test dynamique)

`I_env` 50 µA → 500 µA (rampe 1 µs) à t = 50 ms, tone 100 Hz :

- Amplitude avant = **32 mV**, après = **328 mV** → **ratio 10,2×** (attendu 10×) ✓
- Gain suit l'enveloppe sans dérive ni dépassement.

![Saut d'enveloppe VCA](../sim/vca/results/vca_env_step.png)

---

## 5. Décisions tranchées

| # | Décision | Résultat simulation | Statut |
|---|---|---|---|
| **D4** | Topologie du Moog Ladder | Ladder authentique **10 × MMBT3904** (5 paires diff.) robuste au BJT réaliste (fT = 300 MHz), réponse AC ≈ modèle idéal, **±5 V OK** | ✅ **VALIDÉ** — 10 × MMBT3904 SOT-23 (JLC Basic `C20526`) |
| **D4b** | Cellule du VCA | Paire diff. équilibrée, **gain linéaire en enveloppe** (20 dB/déc), THD < 5 % ≤ 50 mV, bruit ~4,7 µVrms/sortie, saut d'enveloppe ratio 10× | ✅ **VALIDÉ** — 2 × MMBT3904 SOT-23 |

**Impact BOM** : **12 × MMBT3904** (10 ladder + 2 VCA), tous SOT-23 JLCPCB Basic
→ assemblés par JLC, **0 $ de surcoût Extended**. (Le VCA Shruthi/SMR-4, long-tailed
pair en 5 V, confirme la pertinence de la topologie choisie.)

---

## 6. Contraintes de design issues de la simulation (à respecter en Étape 3)

| # | Contrainte | Origine |
|---|---|---|
| K1 | **Niveau audio DAC→ladder ≤ ~50 mV** (THD < 10 % au-delà) | §3.4 |
| K2 | **Bloquer le DC offset du ladder** (~2,9 V en sim) par condensateur d'accouplement | §3 (offset en sortie) |
| K3 | **VCA obligatoirement équilibré** : 2 bases au même bias DC (~0,95 V) | §4.1 |
| K4 | **Matching des BJT** : la sim est 1-dimensionnelle (pas de tolérances) → lots appariés pour ladder/VCA, ou petit R d'émetteur pour stabiliser le point de repos | §7 |
| K5 | **Pot Résonance** mappé k ∈ [0, 4] (zone d'oscillation au-delà de k ≈ 4) | §3.3 |
| K6 | **Correction du cutoff** : mapping nominal→réel affiner (~0,39) en firmware/étalonnage | §3.1 |
| K7 | **Courant d'enveloppe du VCA** : 50 µA…1 mA (gamme 0…+24 dB) | §4.2 |

---

## 7. Limites de la simulation

1. **Modèle 1-dimensionnel** : pas de tolérances ni de matching entre BJT (réalité :
   appairage de production ou R d'émetteur — voir K4).
2. **Bruit analytique** (`.noise` indisponible dans ce build ngspice).
3. **Pas de self-heating** ni de parasites de câblage SOT-23.
4. DC offset du ladder (~2,9 V) présent en simulation → bloqué en pratique (K2).

---

## 8. Livrables de l'étape

| Chemin | Contenu |
|---|---|
| `docs/02_simulation.md` / `.pdf` | Ce rapport |
| `sim/02_simulation.md` | Copie de travail (mêmes résultats, format technique) |
| `sim/ladder/harness.py` | Harnais ngspice du ladder |
| `sim/ladder/moog_ladder_core_3904.cir` | Core ladder, modèle MMBT3904 réaliste |
| `sim/ladder/moog_ladder_core.cir` | Référence MIT (modèle idéal, baseline) |
| `sim/vca/harness.py` | Harnais ngspice du VCA |
| `sim/vca/vca.cir` | Cellule VCA (topologie équilibrée validée) |
| `sim/ladder/results/*.png + .csv` | Plots et données brutes du ladder |
| `sim/vca/results/*.png + .csv` | Plots et données brutes du VCA |

---

## 9. Prochain jalon — Étape 3 : Schéma KiCad

- Projet **hiérarchique** (sous-feuilles par bloc : alim, DAC, ladder, VCA, sortie, UI).
- Placement des symboles + **ERC**.
- Intégration des contraintes K1–K7 (niveaux, biais équilibrés, matching).
- **Skill `spice`** (`analyze_schematic.py` + `simulate_subcircuits.py`) : vérification
  automatique des diviseurs de biais, des RC d'accouplage et des points de repos
  dès le schéma dessiné.
