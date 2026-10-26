# Minecraft Mushroom Propagation Modelling

A data-driven study of mushroom spread in Minecraft, combining a mean-field ODE baseline with empirical data collection and machine learning analysis.

---

## Table of Contents

- [Motivation](#motivation)
- [What We Do](#what-we-do)

---

## Motivation

Mushroom propagation in Minecraft is governed by a small set of local rules:

- A mushroom is triggered by a **random tick**.
- It has a **4% chance** to attempt a spread on each random tick.
- The target must be air, above a solid block, and satisfy light/block-type conditions.
- **Local density cap:** if there are already **five or more same-type mushrooms within a 9×9×3 region**, spreading stops.

These simple rules produce complex emergent behaviour. Our project asks:

1. What does the average growth look like? → **ODE baseline**
2. What does the actual spread look like? → **real-game data collection**
3. What governs spread distance and direction? → **Random Forest + lineage analysis**

---

## What We Do

| Stage | What | Tool |
|---|---|---|
| 1 | Mean-field logistic ODE as a mechanistic baseline | Python (NumPy) |
| 2 | Automated data collection on a Paper server | Java plugin + RCON |
| 3 | Timestamp → tick conversion using live server tick rate | Python + RCON |
| 4 | Random Forest to test predictability of displacement and direction | scikit-learn |
| 5 | Lineage reconstruction to study family trees and displacement distribution | pandas + networkx |
| 6 | 9×9 heatmap of spread around a source mushroom | matplotlib |

