# agent.md — Synth hybride ESP32-S3 + Moog Ladder

> **Briefing durable pour l'agent IA.** À relire en début de session. Ce fichier est la source de
> vérité sur l'état du projet, les contraintes, les décisions et les conventions. À jour à chaque jalon.

**Projet** : `/home/lecorre-m/Local/perso/synth`
**Langue de travail** : français (réponses + doc).

---

## 1. Objectif

Concevoir **de A à Z** un synthétiseur hybride :
- **2 DCO numériques** (firmware ESP32-S3) + **VCF Moog Ladder** + **VCA analogiques discrets**.
- PCB **2 couches ≤ 100×100 mm**, optimisé pour l'assemblage **PCBA JLCPCB**.
- Livré en **5 jalons itératifs**, chaque jalon **validé par l'utilisateur** avant le suivant.

---

## 2. Contraintes non négociables

| # | Contrainte |
|---|---|
| C1 | PCB 2 couches, **max 100×100 mm**. |
| C2 | Optimisé JLCPCB (assemblage SMD PCBA). |
| C3 | **Priorité absolue aux composants JLCPCB "Basic"** (assemblage gratuit). Tout choix **"Extended" doit être justifié** (fonction cœur, aucun équivalent Basic). |
| C4 | **Tout ce qui est sourcé hors JLCPCB est monté en traversant (THT), soudé à la main** (XIAO, module DAC, ICL7660, OLED, jack, pots). JLC assemble le SMD Basic. |
| C5 | USB-MIDI natif via **USB-C intégré à la XIAO** (CC gérés sur la board) + alim 5 V. |
| C6 | Rail négatif (charge pump / inverseur) **bien filtré**. |
| C7 | MCU : **Seeed XIAO ESP32-S3** (dev board, USB-MIDI natif, double cœur DSP + UI, plug-in THT). |
| C8 | VCF : **Moog Ladder** (BJT discrets + AOP Basic). Cutoff/Résonance en **CV direct par potentiomètres**. |
| C9 | VCA : **discret** (paire différentielle BJT), contrôlé par l'enveloppe MCU. |
| C10 | UI : **OLED SSD1306 128×64 I2C** (oscilloscope temps réel fluide). |
| C11 | Pots : 1 gros **Cutoff**, 1 petit **Résonance**, 1 **Mix** (OSC1/OSC2), 1 **Macro Timbre/Densité** (gauche=sinus/triangle, centre=saw/square, droite=complexes/detune/FM/wavefolding). |
| C12 | Sortie **jack 6,35 mm** (PJ-603A / PJ-609, THT). |

---

## 3. Méthodologie — 5 jalons (chaque jalon validé avant le suivant)

1. **Étape 1 — Faisabilité & architecture** : audit env./outils, diagramme de blocs, BOM avec réfs LCSC (Basic/Extended justifiées). → `docs/01_architecture.md`
2. **Étape 2 — Simulation analogique (ngspice)** : netlists SPICE du **Moog Ladder** + **VCA**. Simuler : réponse en fréquence (cutoff), résonance/auto-oscillation, THD, gain & bruit du VCA vs enveloppe. Trancher la topologie du ladder (D4) **avant** le schéma. → `sim/`
3. **Étape 3 — Schéma KiCad** : projet hiérarchique (sous-feuilles par bloc), placement des symboles, **ERC**. → `kicad/`
4. **Étape 4 — Routage & export** : placement ergonomique 100×100, séparation masses analog/numérique, **DRC** règles JLCPCB (pistes min 0,15 mm, vias 0,3/0,6 mm), export **Gerber / BOM / CPL** (kikit via Python de KiCad). → `kicad/`
5. **Étape 5 — Firmware** : C++ PlatformIO / arduino-esp32 (espressif32). USB-MIDI natif, 2 OSC + loi MACRO, ADSR (MIDI), lecture pots (ADC), oscilloscope OLED. → `firmware/`

---

## 4. Décisions clés (état à date — **Étape 1 VALIDÉE 01/12 · Étape 2 VALIDÉE 01/12**)

| # | Décision | Choix retenu | Statut |
|---|---|---|---|
| D1 | DAC audio+enveloppe | **Module GY-PCM5102** I2S (THT plug-in, ~$3) — L=audio, R=enveloppe | ✅ VALIDÉ |
| D2 | Rail −5V | **ICL7660SCPAZ DIP-8** (THT, AliExpress ~$0,15) | ✅ VALIDÉ |
| D3 | MCU | **Seeed XIAO ESP32-S3** (dev board, USB-C + 3V3 + RST/BOOT, plug-in THT, ~10 €) | ✅ VALIDÉ |
| D4 | Topologie Moog Ladder | **Ladder authentique 5 paires diff. = 10 × MMBT3904** (BJT purs, SOT-23 Basic), rails ±5 V. Sim : robuste au BJT réaliste (fT=300 MHz), réponse AC ≈ modèle idéal, ±5 V OK | ✅ VALIDÉ (sim) |
| D4b | VCA discret | **Paire diff. MMBT3904, courant de queue = enveloppe**, topologie **équilibrée** (2 bases même bias DC). Sim : gain linéaire en I_env (20 dB/déc), THD <5 % ≤50 mV, bruit ~4,7 µVrms/sortie, saut d'enveloppe ratio 10× | ✅ VALIDÉ (sim) |
| D5 | Horloge audio (DAC I2S) | Interne 40 MHz (PLL) en v1 ; cristal externe si jitter audible | ✅ (défaut) |
| — | Cutoff/Résonance | CV **analogique direct** par pots (zéro latence MCU) | ✅ |
| — | Mix/Macro | **Numériques** (ADC → firmware, morphing DSP) | ✅ |
| — | Alimentation 3V3/5V | **Fournie par la XIAO** (3V3_OUT 700 mA + VBUS 5V) — plus de LDO séparé | ✅ |

### Sourcing (validé 01/12)
- **JLC assemble : SMD Basic uniquement** (passifs, NE5532/TL072, MMBT3904/5401, diodes, ferrite) → **0 Extended = 0 $ de setup**.
- **AliExpress/Seeed, soudé à la main en THT** : XIAO (plug-in), module GY-PCM5102 (plug-in), ICL7660 DIP-8, OLED 4 pins, jack 6,35 mm, 4 pots.

### Plan de pins XIAO (verrouillé — voir doc §6.5)
I2S: D4=BCLK(G5) · D5=LRCLK(G6) · D6=DIN(G43) · I2C: D2=SDA(G3) · D3=SCL(G4) · ADC: D0=MIX(G1) · D1=MACRO(G2) · USB/3V3/5V/GND intégrés.

### Flux de signal (architecture validée au principe)
```
XIAO ESP32-S3 (core1 = DSP, core0 = USB-MIDI/UI/pots)
   ├─ I2S ──► module GY-PCM5102 ─ L = AUDIO (mix OSC1/OSC2, morphing MACRO)
   │                       └ R = ENVELOPE (ADSR lissée)
   ├─ I2C ──► OLED SSD1306 128×64 (oscilloscope temps réel)
   └─ ADC ──► pot MIX + pot MACRO

AUDIO ─► VCF Moog Ladder (±5V) ◄─ pot CUTOFF (gros) / pot RÉSONANCE (petit)
        ─► VCA discret (paire diff. BJT) ◄─ ENVELOPE (canal R du DAC)
        ─► NE5532 (gain) ─► Jack 6,35 mm
```

---

## 5. BOM (révision 01/12 — sourcing retourné)

### 5.1 Hors JLC — AliExpress/Seeed, soudés à la main en THT (~17 $)
| Réf | Composant | Source | Prix | Montage |
|---|---|---|---|---|
| U_MCU | **Seeed XIAO ESP32-S3** (dev board : USB-C, 3V3 700 mA, 5V, RST/BOOT) | AliExpress | ~10 € (~10,5 $) | THT plug-in (broches 2,54 mm) |
| U_DAC | **Module GY-PCM5102** (PCM5102A, I2S, 32-bit) | AliExpress | ~$3,00 | THT plug-in |
| U_PUMP | **ICL7660SCPAZ** DIP-8 (charge pump) | AliExpress ~$0,15 / LCSC `C565348` | ~$0,15 | THT DIP-8 |
| U_OLED | **OLED 0,96" 128×64 I2C** (SSD1306, 4 pins) | AliExpress | ~$1,50 | THT / plug-in |
| J_OUT | **Jack 6,35 mm** (PJ-603A / PJ-609) | AliExpress ~$0,40 / LCSC `C309273` | ~$0,40 | THT |
| P_CUT/RES/MIX/MAC | **4 potentiomètres** B50 (100 k / 10 k / 10 k / 10 k) | AliExpress/local | ~$1,00 | THT |

> **0 référence Extended chez JLCPCB → 0 $ de frais de setup.**
> Budget prototype : JLC (PCB 2 couches + SMD Basic) ≈ 15–25 $ + pièces THT ≈ 17 $ → **≈ 32–42 $**.

### 5.2 Analogique (Basic)
| Réf | Composant | LCSC | Rôle |
|---|---|---|---|
| U_VCF*/U_OUT | NE5532DR (SOIC-8) | `C7426` | Buffer d'entrée + ampli de sortie (±5V) |
| (alt AOP) | TL072CDT (SO-8) | `C6961` | AOP basse bruit (usage à trancher) |
| Q_LAD1..10 | MMBT3904 (SOT-23, NPN) | `C20526` | Cœur du Moog Ladder (**10** BJT — 5 paires diff.) |
| Q_VCA1..2 | MMBT3904 (SOT-23, NPN) | `C20526` | Paire différentielle du VCA (**2** BJT) |
| D_CL | 1N4148WS (SOD-323) | `C2128` | Clamping / protection ladder |
| D_SH | 1N5819WS (SOD-323, Schottky) | `C191023` | Clamping / charge pump |

### 5.3 Passifs (Basic — tous assemblés JLC)
- **Résistances 0603 1 %** : 100 Ω `C22775`, 1 k `C21190`, 2,7 k `C13167`, 4,7 k `C23162`, 5,1 k `C23186`, 10 k `C25804`, 100 k `C22936`, 1 M `C22935`.
- **MLCC** : 100 nF `C14663`, 10 µF `C19702`, 22 µF `C45783`(0805)/`C12891`(1206), 47 µF `C16780`(0805)/`C96123`(1206), 100 µF `C15008`(1206).
- **Tantale** : 10 µF 16V case-A `C7171` (bulk 3V3).
- **Ferrite** : 0603 600 Ω `C1002` (filtrage −5V / découplage).

### 5.4 Contrôles THT (posés à la main — **exclus du BOM/CPL JLC**)
| Réf | Composant | Rôle |
|---|---|---|
| P_CUT | Pot 16 mm, **B50-100 kΩ** | Cutoff (gros, CV → ladder) |
| P_RES | Pot 9 mm, **B50-10 kΩ** | Résonance (petit, CV → ladder) |
| P_MIX | Pot 9/16 mm, **B50-10 kΩ** | Mix (ADC → firmware) |
| P_MAC | Pot 9/16 mm, **B50-10 kΩ** | Macro Timbre/Densité (ADC → firmware) |

> Aucun potentiomètre dans la lib JLC → soudure manuelle, empreintes dédiées, repérage soigné. (Les 4 pots sont désormais dans la table 5.1 « hors JLC ».)

**Budget** : **0 $ setup JLC** (0 Extended) + JLC PCB/SMD ≈ 15–25 $ + pièces THT ≈ 17 $ → **≈ 32–42 $/prototype**.

---

## 6. Environnement / outils (audit 01/12 — GO)

| Outil | Emplacement / version | Notes |
|---|---|---|
| **KiCad MCP** | 250 outils, backend SWIG | Schéma, ERC, DRC, autoroute, export, base JLCPCB, registre PartReel |
| **KiCad CLI** | flatpak `org.kicad.KiCad` v10.0.8 | `kicad-cli`, `pcbnew` 10.0.8 (pour kikit) |
| **ngspice** | `sim/ngspice` (44.2, deb extrait) | Pas de sudo requis ; prêt pour sim |
| **PlatformIO** | `~/.platformio/penv/bin/pio` 6.1.18 | `espressif32` + `framework-arduinoespressif32` + toolchain Xtensa |
| **kikit** | `~/.venvs/jlcpcb/bin/kikit` 1.8.1 | CLI cassé seul → lancer via Python de KiCad (flatpak) en Étape 4 |
| **Base JLCPCB** | `/home/lecorre-m/.var/app/org.kicad.KiCad/data/kicad-mcp/jlcpcb_parts.db` | SQLite, table `components` (605 416 réf., 351 Basic) |
| **Skill `spice`** | `.opencode/skills/spice` | Sim auto des sous-circuits détectés du schéma KiCad (diviseurs, RC, gain AOP, résonance LC). **À utiliser en Étape 3/4** (nécessite le JSON de l'analyseur de schéma). |

### 6.1 Quirks MCP KiCad / kicad-cli (validés 01–02/12 — **à relire avant chaque session schéma**)
- **Libs standards visibles par le backend MCP uniquement à `/app/extensions/Library/Symbols/symbols/*.kicad_sym`** (sandbox bwrap). Si `search_symbols`/`add_schematic_component` disent « not found »/« 0 symbol libraries » → vérifier que `kicad/sym-lib-table` ET la table globale pointent vers `/app/…`.
- **⚠️ Le backend MCP EMBARQUE sa propre copie des symboles dans `lib_symbols` de la feuille, avec une géométrie de pins parfois DIFFÉRENTE de la vraie lib** (ex. `Device:C` embarqué : pins à ±3,81 mm au lieu de ±5,08 ; longueur 2,794 au lieu de 2,54). Conséquence : **ne jamais déduire la position des pins de la « géométrie standard »** — toujours (a) lire le bloc embarqué dans la feuille, ou (b) vérifier par `get_schematic_pin_locations` / ERC après chaque placement. Le schéma reste auto-cohérent (fils alignés sur les pins embarqués), différence = cosmétique. À nettoyer en 3.7 si besoin.
- **Casse des fichiers** : `power.kicad_sym` est en **minuscules** (`Power.kicad_sym` n'existe pas). Les 2 tables (projet + globale) corrigées.
- **⚠️ `kicad-cli` (flatpak) ne charge PAS la sym-lib-table du projet** (testé : même résultat avec la feuille à la racine du projet). Seule la **table globale** compte pour ERC CLI. → Toutes les libs nécessaires sont désormais dans la **table globale** `/home/lecorre-m/.var/app/org.kicad.KiCad/config/kicad/10.0/sym-lib-table` (13 libs standard + table template). **Pour 3.2 : les libs custom (XIAO/PCM5102/OLED/pots/jack) devront y être ajoutées aussi** (chemin absolu host, visible dans le flatpak).
- **PWR_FLAG** : obligatoire sur chaque rail alimenté en externe (ici `+5V` et `GND`) sinon ERC `power_pin_not_driven`. **Son pin a longueur 0 → ne se connecte qu'à un NŒUD** (endpoint de fil / pin de symbole), PAS au milieu d'un fil.
- `set_schematic_component_property` : le paramètre s'appelle **`name`** (pas `key`).
- `add_schematic_wire` : snap tolérance 1 mm ; avertissement « floating » si extrémité hors pin. `delete_schematic_wire` exige les extrémités EXACTES de `list_schematic_wires`.
- **Rendu fiable** : `kicad-cli sch export svg -o /tmp/opencode/X.svg` → **`-o` est un RÉPÉRISSAGE** ; le SVG réel = `/run/user/1000/.flatpak/org.kicad.KiCad/tmp/opencode/X.svg/<feuille>.svg` → PNG via `.venvs/pdf/bin/python` + cairosvg (dossier de sortie à exister).
- `kicad-cli sch export netlist` : `--format Spice-NGspice` / `kicad_pc2` = « Format non valide » (KiCad 10) → pour vérifier l'électricité, **utiliser `kicad-cli sch erc`** (fiable, rapport complet).
- `kicad-cli` indisponible en natif : **flatpak uniquement** (`flatpak run --branch=stable --arch=x86_64 --command=kicad-cli org.kicad.KiCad …` ; sortie tmp dans `/run/user/1000/.flatpak/org.kicad.KiCad/tmp/`).

---

## 7. État d'avancement

### ✅ Fait
- Audit environnement complet (outils GO).
- Base JLCPCB téléchargée + interrogée (351 Basic identifiés).
- Datasheet/pinout **XIAO ESP32-S3** vérifié (Seeed wiki) : plan de pins verrouillé (I2S/I2C/ADC).
- **Étape 1 rédigée + VALIDÉE** (`docs/01_architecture.md` + `docs/01_architecture.pdf`) ; BOM + sourcing retourné (JLC = SMD Basic ; THT = AliExpress/Seeed).
- **Étape 2 rédigée + VALIDÉE** (`docs/02_simulation.md` + `.pdf` ; copie de travail `sim/02_simulation.md`) :
  - **VCF Moog Ladder** : robuste au MMBT3904 réaliste (fT=300 MHz), suivi cutoff (ratio −3dB constant ~0,39), résonance (pic +8,5 dB à k≈3,6–3,9), auto-osc. k≈4 (f≈890 Hz), THD, **±5 V OK** → **D4 = 10 × MMBT3904 SOT-23**.
  - **VCA** : paire diff. équilibrée, gain linéaire en enveloppe (20 dB/déc), THD <5 % ≤50 mV, bruit ~4,7 µVrms/sortie, saut d'enveloppe ratio 10× → **D4b = 2 × MMBT3904 SOT-23**.
  - **Total 12 × MMBT3904** (10 ladder + 2 VCA), tous SOT-23 JLC Basic.
  - Quirks ngspice 44.2 documentés dans `sim/02_simulation.md` §1 (dont le bug `wrdata` colonnes dupliquées).
- Arborescence : `kicad/`, `firmware/`, `sim/`, `docs/`.

### ⏳ Actif
- **Étape 3 — Schéma KiCad** (découpage 3.0–3.7 validé 01/12 ; VTC **discret** + pots **0…5 V** validés) :
  - **3.0 Cadrage — FAIT** : projet `kicad/synth` (KiCad 10.0.8), racine **A4 paysage** 297×210, 6 sous-feuilles hiérarchiques :
    `sch/01_power` (Alimentation) · `sch/02_ctrlui` (Contrôles & UI) · `sch/03_aint` (Entrée audio + VTC) · `sch/04_ladder` (VCF Moog Ladder) · `sch/05_vca` (VCA discret) · `sch/06_out` (Sortie).
    **Conventions** : fils directs sans labels intra-feuille (liaisons simples) ; labels **hiérarchiques** entre feuilles ; labels **globaux** pour les rails (+5V, −5V, 3V3, GND) ; uniquement symboles/empreintes KiCad (+ custom XIAO/DAC/OLED/jack/pots) ; keep it simple.
  - **3.1 Alimentation — BROUILLON terminé, EN ATTENTE DE VALIDATION** (rendu `docs/img/31_power_draft.png`) :
    U1 ICL7660 DIP-8 `Package_DIP:DIP-8_W7.62mm` (THT) · C1 10 µF 0603 `C19702` (pompes CAP+/CAP−) · C2 47 µF 6,3V 0805 `C16780` (filtre sortie −5V) · C3 100 nF 0805 `C49678` (bypass +5V entrée) · C4 1 nF 0402 `C1523` (OSC→GND) · rails globaux `+5V`/`GND`/`-5V` + **2 PWR_FLAG** (alim externe) · no_connect pin 1 (NC) + pin 6 (LV). **ERC = 0 erreur / 0 warning** (kicad-cli flatpak).
  - **Suivant** : validation 3.1 → 3.2 Contrôles & UI (XIAO custom 12 pins, GY-PCM5102 custom, OLED 4 pins, 4 pots — symboles/footprints custom à créer).

### ⛔ Bloqué / attention
- **kikit** : `ModuleNotFoundError: pcbnew` → à exécuter dans le Python du flatpak KiCad en Étape 4.
- **Niveau audio (issue sim, à caler Étape 3)** : le ladder THD <10 % demande **≤ ~50 mV** d'entrée ; le VCA propre jusqu'à ~50 mV. Le niveau DAC→ladder et le pot Mix doivent être calés là-dessus. DC offset ladder ~2,9 V (sim) → **bloquer par condensateur**.
- **VCA : topologie ÉQUILIBRÉE obligatoire** (2 bases au même bias DC, ~0,95 V) — une paire déséquilibrée donne un point de fonctionnement parasite (en sim et à craindre au réel). Voir `sim/02_simulation.md` §3.
- **Matching BJT** : sim = modèle 1-dimensionnel (pas de tolérances/matching). En pratique : lots appariés pour le ladder/VCA, ou petit R d'émetteur pour stabiliser le point de repos.
- **XIAO** : vérifier que les broches 2,54 mm de la version achetée correspondent au plan de pins (D0-D6) — à confirmer à la commande.
- **Module GY-PCM5102** : vérifier le câblage I2S exact (BCLK/LRCLK/DIN/MCLK) et la présence d'une sortie analogique L/R accessible (pas seulement le jack) → à confirmer à la commande (Étape 3).

---

## 8. Prochaines étapes
1. ~~Validation Étape 1~~ ✅ **faite (01/12)** : D1=(b) GY-PCM5102 · D2=ICL7660 DIP-8 · D3=XIAO ESP32-S3.
2. ~~Étape 2~~ ✅ **faite (01/12)** : ladder + VCA simulés, D4/D4b tranchés (12 × MMBT3904).
3. **Étape 3** : projet KiCad hiérarchique (MCP) → ERC. **Utiliser le skill `spice`** (`analyze_schematic.py` + `simulate_subcircuits.py`) pour vérifier automatiquement les diviseurs de biais, les RC d'accouplage, le point de repos du ladder/VCA après dessin.
4. **Étape 4** : routage 100×100 + séparation masses + DRC JLC + Gerber/BOM/CPL (kikit via flatpak python).
5. **Étape 5** : firmware PlatformIO (USB-MIDI, 2 OSC + MACRO, ADSR, ADC, oscilloscope OLED).

---

## 9. Fichiers / chemins de référence
| Chemin | Contenu |
|---|---|
| `agent.md` | Ce briefing (source de vérité état du projet) |
| `docs/01_architecture.md` / `.pdf` | Rapport Étape 1 (faisabilité, blocs, BOM, décisions) |
| `docs/02_simulation.md` / `.pdf` | Rapport Étape 2 (sim ngspice ladder + VCA, D4/D4b tranchés) |
| `docs/md2pdf.py` | Générateur PDF des rapports (`.venvs/pdf/bin/python docs/md2pdf.py <md>` — weasyprint, images relatives incluses) |
| `sim/` | Netlists SPICE + résultats ngspice (Étape 2) |
| `sim/ngspice` | Binaire ngspice 44.2 |
| `kicad/` | Projet KiCad (schéma, PCB, exports — Étapes 3/4) |
| `firmware/` | Firmware PlatformIO (Étape 5) |
| `~/.var/app/org.kicad.KiCad/data/kicad-mcp/jlcpcb_parts.db` | Base SQLite JLCPCB (sourcing) |
| `~/.platformio/penv/bin/pio` | PlatformIO CLI |

**Référence MCU** : wiki Seeed XIAO ESP32-S3 (`https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/`) — pinout D0-D11, 3V3_OUT, 5V.

---

## 10. Conventions de travail
- **Répondre en français.**
- **Sourcing JLCPCB** : toujours vérifier une réf. LCSC en DB (`jlcpcb_parts.db`) **avant** de la citer dans le BOM (lcsc, library_type, stock, prix).
- **Extended = toujours justifié** ; minimiser leur nombre (setup 3 $/réf.).
- **THT = tout ce qui est sourcé hors JLCPCB** (contrainte 01/12) : XIAO, module DAC, ICL7660, OLED, jack, pots ; sinon SMD Basic.
- **Règles DRC JLCPCB** : pistes min **0,15 mm**, vias **0,3/0,6 mm**, séparation masses analog/num (star ground).
- **Itératif** : ne pas démarrer un jalon sans validation explicite du précédent.
- **Pas de sudo** : installer via pip venv / deb extrait / flatpak.
