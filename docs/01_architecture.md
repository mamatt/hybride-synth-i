# Synth Hybrid — Étape 1 : Setup & Architecture

> Synthétiseur hybride : DCO numérique (ESP32-S3) + VCF/VCA analogique (Moog Ladder + VCA discret).
> PCB 2 couches, ≤ 100×100 mm, optimisé JLCPCB (assemblage PCBA).

> **⚠️ Révision 01/12 (sourcing) — VALIDÉE** — Contrainte : **tout ce qui est sourcé hors JLCPCB est monté en traversant (THT), soudé à la main.**
> JLC assemble uniquement le SMD « Basic » (passifs + AOP + BJT + diodes) ; MCU / DAC / ICL7660 / OLED / jack 6,35 mm / pots = **AliExpress, THT** → **0 Extended chez JLC = 0 $ de setup.**
> **Décisions verrouillées (01/12)** :
> - **D1 = (b)** DAC : module **GY-PCM5102** I2S (THT plug-in, ~3 $) — qualité cœur du projet + diversité des formes d'onde.
> - **D2** : **ICL7660SCPAZ DIP-8** (THT, ~0,15 $) pour le rail −5 V.
> - **D3 = dev board** : **Seeed XIAO ESP32-S3** (21×17,8 mm, USB-C intégré, 3V3 700 mA, 5 V VBUS, boutons RST/BOOT) — plug-in THT, ~10 € (prix AliExpress constaté 01/12).
> **Conséquences** : plus besoin d'**AMS1117** (3V3 fourni par la XIAO) ni de **connecteur USB-C** (intégré) → encore 2 Extended de moins.

---

## 1. Audit de l'environnement / outils

| Outil | Statut | Détail |
|---|---|---|
| **KiCad MCP** | ✅ OK | 250 outils, backend SWIG. Schéma, symboles, empreintes, ERC, DRC, autoroute (freerouting), export Gerber/BOM/CPL/POS, base JLCPCB + registre PartReel + recherche DigiKey. |
| **KiCad CLI** | ✅ OK | v10.0.8 (flatpak `org.kicad.KiCad`). Module Python `pcbnew` 10.0.8 fonctionnel. |
| **ngspice** | ✅ OK (build local) | 44.2 extrait depuis le `.deb` Ubuntu → `sim/ngspice` (pas de sudo requis). Prêt pour la simulation analogique. |
| **PlatformIO** | ✅ OK | 6.1.18 (`~/.platformio/penv/bin/pio`) + `espressif32@8.0.0` + `framework-arduinoespressif32@4.30312` + toolchain Xtensa. Prêt pour le firmware ESP32-S3. |
| **kikit** | ⚠️ OK (avec pcbnew) | Installé dans `~/.venvs/jlcpcb`. Nécessite `pcbnew` → à lancer via le Python de KiCad (flatpak) en Étape 4 pour générer BOM/CPL JLCPCB. |
| **Base JLCPCB** | ✅ OK | Téléchargée (605 416 références, **351 Basic**). Recherche locale rapide. |
| Python / git / make / gcc | ✅ OK | 3.13.7. |

**Verdict faisabilité : GO.** Tous les jalons sont couverts par des outils disponibles.

---

## 2. Diagramme de blocs

```
   ┌────────────────────────── CERVEAU : XIAO ESP32-S3 (dev board, plug-in THT) ───────────────┐
   │  USB-C intégré (5V VBUS + USB-MIDI natif) · 3V3_OUT 700 mA · boutons RST/BOOT            │
   │  Core 0 : USB-MIDI + UI (OLED) + lecture pots (ADC) + ADSR/enveloppe                     │
   │  Core 1 : DSP audio -> OSC1 + OSC2 (morphing MACRO) -> mix (MIX) -> echantillons I2S    │
   └──────┬───────────────────────────┬───────────────────────────┬────────────────────────────┘
          │ I2S (BCLK/LRCLK/DIN)      │ I2C (SDA/SCL)             │ ADC (MIX, MACRO)
          ▼                           ▼                           ▼
   ┌───────────────────┐        ┌──────────────┐          (pots MIX + MACRO, THT)
   │ GY-PCM5102 (module)│       │  OLED SSD1306│
   │ 32-bit, I2S, THT  │       │  128x64 I2C  │
   │ L = AUDIO          │       │  oscilloscope│
   │ R = ENVELOPE       │       └──────────────┘
   └──────┬───────┬─────┘
          │       │
   AUDIO  │       │  ENVELOPE (lissée)
          │       │
          ▼       │
    ┌────────────────────┐      ┌──────────────────────────────┐
    │  VCF : MOOG LADDER │◄─────┤  CV CUTOFF  ◄── Pot Cutoff (gros, THT)
    │  4 pôles, ±5V      │      │  CV RESO    ◄── Pot Résonance (petit, THT)
    │  (4× MMBT3904 + AOP)│     └──────────────────────────────┘
    └──────────┬─────────┘
               ▼
    ┌────────────────────┐
    │  VCA discret       │◄──── ENVELOPE (canal R du DAC)
    │  (paire diff. BJT) │
    └──────────┬─────────┘
               ▼
    ┌────────────────────┐
    │  Ampli de sortie  │
    │  (NE5532, gain)   │
    └──────────┬─────────┘
               ▼
        ┌──────────────┐
        │ Jack 6.35 mm │  (sortie audio, THT)
        └──────────────┘

   ALIMENTATION :
     USB-C (sur XIAO) -> 5V VBUS ──► rail +5V (analogique, filtré) ──► ICL7660 DIP-8 ──► -5V
                            └──────► 3V3_OUT (XIAO, 700mA) ──► DAC, OLED, logique

   Contrôles numériques (lus par ADC du MCU) :
    • Pot MIX    -> balance OSC1/OSC2 (mix numérique)
    • Pot MACRO  -> morphing des formes d'onde (sinus->dent de scie->complexes/FM/wavefold)
```

### Flux de signal
1. **DCO** : les 2 oscillateurs sont calculés dans le firmware (core 1). Le pot **MACRO** fait évoluer continument la forme d'onde de chaque osc (gauche = simple/légère, centre = scie/carrée, droite = complexe/détunée/FM/wavefolding). Le pot **MIX** pondère OSC1/OSC2.
2. **Conversion** (D1 à trancher) :
   - **(a) PWM** — le mélange est généré par **PWM haute fréquence** (timer LEDC du S3, 2ᵉ voie PWM pour l'enveloppe) → RC → buffer NE5532. Tout Basic, 0 pièce THT.
   - **(b) DAC I2S** — le mélange part en I2S vers un **module GY-PCM5102** (THT plug-in) : canal L = audio, canal R = **enveloppe** (ADSR lissée).
   Les 2 voies donnent l'audio + une tension d'enveloppe pour piloter le gain du VCA.
3. **VCF** : le **Moog Ladder** (4 pôles, ±5V) est contrôlé en tension directement par les pots **Cutoff** (gros) et **Résonance** (petit) — CV analogique, réponse instantanée, sans latence MCU.
4. **VCA** : le VCA discret est piloté par l'enveloppe → gate du son.
5. **Sortie** : ampli de sortie (NE5532) → **jack 6,35 mm (THT)**.
6. **UI** : l'OLED affiche l'oscilloscope de la forme d'onde résultante (échantillons lus depuis le tampon audio), en temps réel.

### Pourquoi ce découpage
- **Cutoff/Résonance = CV analogique direct** : zéro latence, feel analogique, pas de DAC/PWM à filtrer pour ces 2 paramètres (le MCU n'a pas de DAC interne).
- **Audio + Enveloppe** (D1) : le MCU (S3) n'a **pas de DAC interne** → (a) 2 voies **PWM** haute fréquence + RC + buffer (tout Basic) ou (b) **module I2S** (L = audio, R = enveloppe lissée). Le TSSOP-20 en SMD étant exclu (contrainte THT), seul le module plug-in GY-PCM5102 est envisageable en (b).
- **Mix/Macro = numériques** : ces 2 paramètres pilotent le DSP, donc lus par ADC et appliqués en firmware (plus propre qu'un crossfade analogique, et cohérent avec des oscillateurs numériques).

---

## 3. Architecture d'alimentation

| Rail | Source | Usage | Composant |
|---|---|---|---|
| **5V** | **VBUS de la XIAO** (USB-C intégré) | Rail analogique +5V + charge pump | intégré (câble USB 5 V) |
| **3V3** | **3V3_OUT de la XIAO** (LDO intégré, 700 mA) | DAC (module), OLED, logique | intégré |
| **-5V** | **ICL7660SCPAZ DIP-8** (5V→−5V) | Rail négatif analogique (VCF/VCA/AOP) | AliExpress ~$0,15 (THT) / `C565348` |
| **GND** | commun (star ground, séparation ana/digi) | — | — |

- Le **Moog Ladder** et le **VCA** tournent en **±5V** (headroom, faible distorsion, auto-oscillation propre en résonance).
- Le **DAC (module GY-PCM5102, 3V3)** sort un signal référencé GND (centré ~1,65 V pour l'audio) → **couplage AC + réseau de biais** pour l'injecter dans le domaine ±5V (détail Étape 2/3).
- Filtrage du −5V : condensateurs d'entrée/sortie + ferrite pour éviter que le bruit du charge pump ne rentre dans le VCF.
- **Budget courant 5 V** : DAC ~50 mA + OLED ~20 mA + XIAO (MCU+USB) ~100-250 mA + ICL7660 ~30 mA ≈ **< 400 mA** → OK sur un port USB 5 V (500 mA min).

---

## 4. Liste des composants clés (réfs LCSC / statut JLCPCB)

### 4.1 Cœur système

| Réf | Composant | LCSC | Statut | Prix/unité | Justification |
|---|---|---|---|---|---|
| U_MCU | **Seeed XIAO ESP32-S3** (dev board : WROOM-1 + USB-C + 3V3 + RST/BOOT) | AliExpress ~10 € | **THT plug-in** | ~10 € | Cerveau. **Plug-in THT** (broches 2,54 mm). Apporte USB-C (USB-MIDI), 3V3 (700 mA), 5 V. **D3 validé.** |
| — | **USB-C** : ~~posé séparément~~ | **intégré à la XIAO** | — | — | Plus de connecteur à poser (CC déjà gérés sur la board). |
| — | **LDO 3V3** : ~~AMS1117~~ | **intégré à la XIAO** (3V3_OUT, 700 mA) | — | — | Plus de régulateur séparé. |
| U_PUMP | **ICL7660SCPAZ** (DIP-8, charge pump) | AliExpress ~$0,15 (ou `C565348`) | **THT main** | $0,15 | Rail −5V. **DIP-8 traversant**. **D2 validé.** |
| U_DAC | **Module GY-PCM5102** (PCM5102A, I2S, 32-bit) | AliExpress ~$3 | **THT plug-in** | $3 | DAC audio (L) + enveloppe (R). Module pré-soudé, **D1=(b) validé** — cœur qualité + diversité des formes. |
| U_OLED | **OLED 0,96" 128×64 I2C** (SSD1306) — 4 pins THT | AliExpress ~$1,50 | **THT / plug-in** | $1,50 | Affichage oscilloscope. |
| J_OUT | **Jack 6,35 mm THT** (PJ-603A / PJ-609) | AliExpress ~$0,40 (ou `C309273`) | **THT main** | $0,40 | Sortie audio. **Traversant**. |
| SW_RST | **Tactile 5,1×5,1** (SMD) | `C318884` | **Basic** | $0.02 | Reset MCU. |
| D_LED | **LED 0603 rouge** | `C2286` | **Basic** | $0.008 | Indicateur d'alimentation/activité. |

### 4.2 Section analogique (VCF / VCA / ampli)

| Réf | Composant | LCSC | Statut | Prix | Rôle |
|---|---|---|---|---|---|
| U_VCF1/2 | **NE5532DR** (SOIC-8, AOP double, 10 MHz, basse bruit) | `C7426` | **Basic** | $0.16 | Buffer d'entrée + ampli de sortie (±5V) + **driver d'enveloppe du VCA** (U4-B, inv.). |
| Q_LAD1..4 | **MMBT3904** (SOT-23, NPN) | `C20526` | **Basic** | $0.012 | Cœur du Moog Ladder (4 étages). |
| U_VCA | **LM13700N** (DIP-16, OTA double + buffers) | `C51600999` | **THT main** | ~$0,50 | **VCA** (OTA). Gain ∝ IABC, piloté par le driver d'enveloppe. **DIP-16 traversant.** |
| Q_IABC | **MMBT3906** (PNP, SOT-23) | `C8325` | **Basic** | $0.012 | Source de courant IABC (driver du VCA, émetteur → R26). |
| D_CL1/2 | **1N4148WS** (SOD-323) | `C2128` | **Basic** | $0.015 | Clamping / protection du ladder. |
| D_SH* | **1N5819WS** (SOD-323, Schottky) | `C191023` | **Basic** | $0.014 | Clamping / charge pump. |

### 4.3 Passifs (tous Basic, assemblés JLCPCB)

- **Résistances 0603/0805 1 %** (épaisseur film) : valeurs courantes disponibles en Basic (100 Ω `C22775`, 1 k `C21190`, 2,7 k `C13167`, 4,7 k `C23162`, 5,1 k `C23186`, 10 k `C25804`, 100 k `C22936`, 1 M `C22935`, etc.).
- **Condensateurs MLCC 0402/0603/0805/1206** : 100 nF `C14663`, 1 µF, 10 µF `C19702`, 22 µF `C45783`/`C12891`, 47 µF `C16780`, 100 µF `C15008`.
- **Tantale 10 µF 16V** (case A) `C7171` (Basic) : bulk 3V3.
- **Ferrite 0603 600 Ω** `C1002` (Basic) : découplage / filtrage du -5V.

> **VCA LM13700 (Étape 3b)** : passifs ajoutés — R **33 k** (R25, gain driver), **220 Ω** (R26, retour émetteur), **510 Ω** (R27, charge OTA), **1 M** (R28, bias IN+), tous 0603 Basic ; C **10 µF** 0603 (C30, sortie). C29 recalé 68 nF → **10 µF** (couplage VCF→VCA). Retraits : Q1, Q16, Q17 (ancien driver BJT), R3–R5, R25–R32 (ancienne numérotation), C31.

### 4.4 Contrôles THT (soudés à la main — non assemblés JLCPCB)

> **⚠️ Révision 01/12 (validée)** : la contrainte s'élargit — **tout ce qui est sourcé hors JLCPCB (MCU, DAC, ICL7660, OLED, jack 6,35 mm) est monté en traversant**. MCU = **XIAO ESP32-S3** (plug-in THT, broches 2,54 mm) · DAC = **module GY-PCM5102** (plug-in THT) · ICL7660 = **DIP-8** · OLED = 4 pins · jack 6,35 mm + pots = THT standards.

| Réf | Composant | Type | Rôle |
|---|---|---|---|
| P_CUT | **Potentiomètre 16 mm, B50-100 kΩ** (log) | THT | **Cutoff** (gros, CV → ladder) |
| P_RES | **Potentiomètre 9 mm, B50-10 kΩ** | THT | **Résonance** (petit, CV → ladder) |
| P_MIX | **Potentiomètre 9/16 mm, B50-10 kΩ** | THT | **Mix** (ADC → firmware) |
| P_MAC | **Potentiomètre 9/16 mm, B50-10 kΩ** | THT | **Macro Timbre/Densité** (ADC → firmware) |

> Les pots analogiques ne sont **pas** dans la bibliothèque JLCPCB → posés à la main (conforme à la contrainte « THT limité aux connecteurs et potentiomètres »). Empreintes dédiées sur le PCB ; exclus du BOM/CPL d'assemblage JLCPCB.

---

## 5. Sourcing & budget (révisé 01/12)

**Nouvelle logique de sourcing** : JLCPCB assemble **uniquement le SMD « Basic »** (passifs + AOP + BJT + LDO + diodes). Les pièces commandées **hors JLC (AliExpress)** sont **soudées à la main en traversant** :

| Pièce (AliExpress/Seeed) | Prix | Montage |
|---|---|---|
| **XIAO ESP32-S3** (dev board, USB-C+3V3+RST/BOOT) | ~10 € | THT plug-in |
| **Module GY-PCM5102** (DAC I2S) | ~$3,00 | THT plug-in |
| ICL7660SCPAZ DIP-8 | ~$0,15 | THT |
| Jack 6,35 mm | ~$0,40 | THT |
| OLED 0,96" (4 pins) | ~$1,50 | THT / plug-in |
| 4 potentiomètres | ~$1,00 | THT |

**Conséquence clé** : **0 référence Extended dans la commande JLC → frais de setup JLCPCB = 0 $** (au lieu de 18 $).

**Budget prototype** : JLC (PCB 2 couches + assemblage SMD Basic, ~5 pcs) ≈ 15–25 $ + pièces THT ≈ 17 $ (XIAO 10 € + DAC 3 $ + ICL 0,15 $ + OLED 1,5 $ + jack 0,4 $ + pots 1 $) → **≈ 32–42 $** (0 $ de setup Extended).

---

## 6. Décisions clés & arbitrages (**validées 01/12**)

| # | Décision | Alternative | Recommandation |
|---|---|---|---|
| D1 | **DAC audio+enveloppe** | (a) PWM ESP32-S3 + RC · (b) **module GY-PCM5102** I2S (THT plug-in, ~$3) | **✅ VALIDÉ = (b) module GY-PCM5102** — cœur du projet : qualité + diversité des formes d'onde rapides. |
| D2 | **Rail −5V via ICL7660SCPAZ** (DIP-8 THT, AliExpress ~$0,15) | Masse virtuelle (diviseur + buffer NE5532, tout Basic) | **✅ VALIDÉ = ICL7660 DIP-8** — ±5V = meilleur VCF/VCA. THT = soudure simple. |
| D3 | **Forme MCU** | (a) WROOM-1 sur pads THT · (b) **dev board** (USB-C + MCU intégrés) | **✅ VALIDÉ = dev board : Seeed XIAO ESP32-S3** (21×17,8 mm, USB-C, 3V3 700 mA, RST/BOOT) — plug-in THT, tient en 100×100 avec marge. |
| D4 | **Moog Ladder** : topologie (4 AOP+4 BJT vs 4 BJT purs) | — | À trancher en **Étape 2** (simulation ngspice) selon robustesse/bruit. |
| D5 | **Horloge audio** (D1=b, DAC I2S) : horloge interne 40 MHz de la XIAO (PLL/diviseurs) | Cristal audio externe 24,576/25 MHz (jitter ↓) | **Interne** pour v1 ; cristal externe en option si jitter audible. |

---

## 6.5. Plan de pins XIAO ESP32-S3 (verrouillé)

| Signal | Pin XIAO | GPIO | Fonction MCU | Remarque |
|---|---|---|---|---|
| I2S BCLK | D4 | GPIO5 | `I2S_BCLK` | |
| I2S LRCLK | D5 | GPIO6 | `I2S_LRCLK` | |
| I2S DIN (SD) | D6 | GPIO43 | `I2S_SD` | |
| I2C SDA (OLED) | D2 | GPIO3 | `I2C_SDA` | ADC1_CH2 (free, non utilisé en ADC) |
| I2C SCL (OLED) | D3 | GPIO4 | `I2C_SCL` | |
| ADC — Pot MIX | D0 | GPIO1 | `ADC1_CH0` | |
| ADC — Pot MACRO | D1 | GPIO2 | `ADC1_CH1` | |
| USB-MIDI | USB-C intégré | GPIO19/20 | `USB` | Natif, aucun pin à câbler |
| 3V3 / GND | 3V3 / GND | — | — | Alim logique + DAC + OLED |
| 5V (VBUS) | 5V | — | — | Rail analogique +5V + ICL7660 |

> D7/D8 (GPIO44/GPIO7) et D11/D12 (GPIO42/41) restent libres (expansion : LED user = GPIO21 intégré, reset/boot = boutons intégrés).

## 7. Risques / points d'attention

- **Bruit numérique → analogique** : séparation des masses (GND analogique / numérique), star ground, filtrage du -5V, placement MCU+OLED loin du VCF. Traité au routage (Étape 4).
- **Niveau DAC/PWM → ladder ±5V** : couplage AC + réseau de biais à dimensionner (Étape 2).
- **Assemblage THT manuel** (contrainte 01/12) : **XIAO** (plug-in broches), **module GY-PCM5102** (plug-in), **ICL7660 DIP-8**, OLED (4 pins), jack 6,35 mm, 4 pots → prévoir **empreintes THT généreuses**, repérage soigné et **BOM JLCPCB sans ces pièces**. Les 2 plug-ins (XIAO, DAC) simplifient la soudure (pas de SMD difficile).
- **Pins XIAO** : plan de câblage verrouillé (I2S = D4/D5/D6 → GPIO5/6/43 ; I2C = D2/D3 → GPIO3/4 ; ADC = D0/D1 → GPIO1/2). À respecter au schéma (Étape 3) — le firmware (Étape 5) en dépend.
- **kikit** : à exécuter sous le Python de KiCad (pcbnew) pour le BOM/CPL JLCPCB (Étape 4).

---

## 8. Prochain jalon — Étape 2 : Simulation analogique

- Netlists SPICE du **Moog Ladder** (±5V) et du **VCA** discret.
- Simulation `ngspice` : réponse en fréquence (cutoff), résonance (auto-oscillation), THD, gain/bruit du VCA vs enveloppe.
- Validation des valeurs R/C et de la topologie (D4) avant schéma.
