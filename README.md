# Hybrid Synth

Synthétiseur hybride à deux voix : **DCO numérique sur ESP32-S3** + **filtrage et atténuation analogiques** (Moog Ladder + VCA OTA), le tout sur un PCB 2 couches ≤ 100×100 mm, assemblé en grande partie chez JLCPCB.

L'idée : la précision et la stabilité d'un générateur d'ondes numériques, la saturation et le caractère d'un ladder filter discret, et le contrôle du volume par un VCA à transconductance (OTA) piloté par une enveloppe — le tout câblé sur une seule carte, avec une XIAO ESP32-S3 en plug-in comme cerveau.

---

## Blocs fonctionnels

| Bloc | Solution | Notes |
|---|---|---|
| Cerveau | **Seeed XIAO ESP32-S3** (dev board) | USB-C intégré (USB-MIDI natif), 3V3 700 mA, boutons RST/BOOT — plug-in THT |
| DAC audio + enveloppe | **Module GY-PCM5102** (PCM5102A, I2S) | L = audio, R = enveloppe — THT plug-in |
| Oscillateurs | 2 × DCO numériques (firmware) | Morphing par macro |
| VCF | **Moog Ladder** (4 × MMBT3904) | Cutoff + résonance par potentiomètres |
| VCA | **LM13700N** (OTA, DIP-16) | Gain ∝ courant IABC, driver d'enveloppe NE5532 + MMBT3906 |
| Ampli de sortie | NE5532 (±5 V) | Vers jack 6,35 mm |
| Affichage | OLED 0,96" SSD1306 | Oscilloscope / UI |
| Rail négatif | **ICL7660** (charge pump, DIP-8) | −5 V |

---

## Organisation du dépôt

```
├── kicad/            Schémas (7 feuilles), PCB, bibliothèques, netlists, rapports ERC
├── sim/              Simulations SPICE (ngspice)
│   ├── ladder/       VCF : auto-oscillation, THD, réponse en fréquence
│   ├── vca/          VCA (ancienne version BJT)
│   └── vca_lm13700/  VCA (version OTA LM13700 — driver, gain, THD, bande)
├── docs/             Cahier d'architecture + rapport de simulation (md + pdf)
├── firmware/         Code ESP32-S3 (PlatformIO)
├── KiCAD-MCP-Server/ Outil d'interopération KiCad (source, dépendances à installer séparément)
├── agent.md          Notes de travail de l'agent
└── opencode.json     Configuration du projet
```

> Les dumps bruts SPICE (`.csv`) et les sauvegardes KiCad (`.history/`) sont exclus du dépôt (voir `.gitignore`) — ils se régénèrent depuis les testbenches `.cir`.

---

## État du projet

- **Jalons 1–3** validés : architecture, sourcing, schémas (ERC 0 erreur sur les 7 feuilles).
- **Étape 3b** — Refonte du VCA en OTA **LM13700** : 4 simulations SPICE validées (linéarité du driver, gain vs enveloppe, THD, bande passante).
- **À venir** : routage PCB, DRC, gerbers, firmware (MIDI, DSP, ADSR).

## Outils

- **KiCad 10** (flatpak) + **KiCad MCP** (250 outils) — schéma, ERC, netlist, export JLCPCB
- **ngspice 44.2** (build local) — simulation analogique
- **PlatformIO** — firmware ESP32-S3

## Détails

- [Architecture & sourcing](docs/01_architecture.md)
- [Rapport de simulation](docs/02_simulation.md)
