# Minecraft Mushroom Propagation & Farming Optimization Model

A data-driven study to find the **best way to plant mushrooms on a flat `31×31` Minecraft farm** over `50,000` game ticks (about 42 minutes at normal speed). It combines a fast computer simulation ([mushroom_sim.py](mushroom_sim.py)), smart layout search, and **54 real tests on a live Paper Minecraft server** (`1,274` logged mushroom spreads).

---

## Table of Contents

- [Key results and live server checks](#key-results-and-live-server-checks)
  - [Optimal mushroom layouts (final outcome)](#optimal-mushroom-layouts-final-outcome)
  - [Live server check of the optimal layout (Preset Best, 8 runs)](#live-server-check-of-the-optimal-layout-preset-best-8-runs)
  - [Best single-colour layouts](#best-single-colour-layouts)
  - [Checking the simulator against 46 real single-colour runs](#checking-the-simulator-against-46-real-single-colour-runs)
- [How Minecraft spreads mushrooms](#how-minecraft-spreads-mushrooms)
- [How the simulation works](#how-the-simulation-works)
- [How we search for the best layout](#how-we-search-for-the-best-layout)
- [Automated Minecraft server scripts (RCON)](#automated-minecraft-server-scripts-rcon)
- [Project overview](#project-overview)
- [Setup and dependencies](#setup-and-dependencies)
- [Scope and limitations](#scope-and-limitations)

---

## Key results and live server checks

### Optimal mushroom layouts (final outcome)

Because Minecraft counts **red and brown mushrooms separately** for the `9×9` crowding limit (`< 5` same-colour mushrooms), staggering red and brown grids in the gaps between each other on the **exact same `31×31` floor** nearly doubles the harvest—with only ~4–6% loss per starter from physical non-air blocking.

- **Best balanced layout (`Preset Best`)**: **`25 Red + 25 Brown` at spacing `6`** (Red at `{1, 7, 13, 19, 25}`, Brown staggered at `{4, 10, 16, 22, 28}`) → averages **88.7** final mushrooms (**+38.7** new; confirmed live at **88.1**).
- **Biggest total harvest (`Preset Max`)**: **`36 Red + 36 Brown` at spacing `5`** (Red at `{1, 6, 11, 16, 21, 26}`, Brown staggered at `{3, 8, 13, 18, 23, 28}`) → averages **120.3** final mushrooms (**+48.3** new).

| Layout (`Red + Brown`, spacing) | Starters | Average final | Average new | New per starter | Score (`c = 0.5`) | Max-harvest score (`c = 0.0`) |
|---|---:|---:|---:|---:|---:|---:|
| **Mixed `25 + 25`, spacing `6`** *(best balanced)* | 50 | **88.73 ± 0.93** | **38.73** | **0.775** | **13.396** | 38.396 |
| Mixed `36 + 25`, spacing `6` *(asymmetric)* | 61 | 104.79 | 43.79 | 0.718 | 12.952 | 43.452 |
| **Mixed `36 + 36`, spacing `5`** *(biggest harvest)* | 72 | **120.26 ± 0.85** | **48.26** | 0.670 | 11.947 | **47.947** |
| Single `25`, spacing `6` *(reference)* | 25 | 45.26 | 20.26 | 0.810 | 7.517 | 20.017 |
| Single `36`, spacing `5` *(reference)* | 36 | 61.62 | 25.62 | 0.712 | 7.376 | 25.376 |

![Dual-species hybrid diagnostics](stochastic_outputs/hybrid_dual_species.png)

### Live server check of the optimal layout (Preset Best, 8 runs)

To test our top balanced layout on real Minecraft, we ran `8` isolated `50,000`-tick tests of **`Preset Best` (`25 Red + 25 Brown, spacing 6`)** using [Rcon_hybrid/](Rcon_hybrid/README.md) (`305` new mushrooms, `305/305` logged in-bounds):

| Metric | Real Minecraft Server (`8` runs) | Mixed Simulator (`200` runs) | Match |
|---|---:|---:|---|
| **Final total (`Red + Brown`)** | **88.12** (SD 8.29, 95% CI `[82.38, 93.87]`) | **88.73** (SD 6.68) | Diff `-0.61` (**`p = 0.84`**) |
| **New mushrooms** | **38.12** (Red `18.75`, Brown `19.38`) | **38.73** | Red vs. Brown symmetry `p = 0.83` |
| **New per starter (`new / 50`)** | **0.762** | **0.775** | Confirms ~4–5% physical blocking |
| **Cost-adjusted score (`c = 0.5`)** | **12.711** | **13.396** | **+87%** more new mushrooms than `(24, 6)` |

### Best single-colour layouts

If you only have one colour of mushroom, two rules govern the best layout over `50,000` ticks:

- **Never plant 4 blocks apart or closer**: Neighbouring mushrooms immediately count toward each other's `9×9` crowding limit (`5` same-colour mushrooms), choking off growth.
- **Avoid planting flush against the walls**: At spacing `6`, up to `25` mushrooms (`5×5` grid) sit 3 blocks inside the glass border (`~0.81` new per starter). Planting `26–36` at spacing `6` pushes the outer ring right against the glass wall (`~0.69–0.74` new per starter). Switching to **`36` mushrooms at spacing `5`** keeps a 2–3 block wall gap while still avoiding the crowding limit:

| Metric | Best 6×6: `(36, 5)` | Compact 5×5: `(25, 6)` | Tested ref: `(31, 6)` |
|---|---:|---:|---:|
| Average final mushrooms | **61.58 ± 0.70** | 45.14 | 53.43 |
| Average new mushrooms | **25.58** | 20.14 | 22.43 |
| Typical range (10th–90th %) | **55–67** | 39–51 | 46–61 |
| Cost-adjusted score (`c = 0.5`) | **7.324** | **7.38** | 6.658 |

### Checking the simulator against 46 real single-colour runs

Before building the mixed-farm model, we verified our flat-farm simulator against `46` isolated single-colour tests on the Paper server (`50,000` ticks each, glass border around the `31×31` floor, `randomTickSpeed = 3`) using [Rcon_opti/](Rcon_opti/README.md) and `MushroomLogger`: `23` runs of `24` red mushrooms (`468` spreads) and `23` runs of `31` red mushrooms (`501` spreads).

With **zero tweaked parameters**, the simulator matches the real server on harvest size, spread distance, and the 4% spread chance:

| What we measured | Real Minecraft Server (`23` runs each) | Our Simulator (`500` runs) | Match |
|---|---:|---:|---|
| **24 mushrooms, 6 apart** (final count) | **44.35** (SD 5.39) | **43.81** (SD 4.74) | `p = 0.60` (matches) |
| **31 mushrooms, 6 apart** (final count) | **52.78** (SD 3.91) | **53.48** (SD 4.92) | `p = 0.52` (matches) |
| **Average spread distance** (`969` spreads) | **1.839** blocks | **1.894** blocks | Ring clustering `p = 0.07` (matches) |
| **Spread chance per random check** | **3.98%** (95% range `3.77–4.19%`) | **4.00%** (`1 in 25`) | Confirms vanilla `4%` rule |

![Empirical validation](stochastic_outputs/empirical_validation.png)

All tables and figures are saved under `stochastic_outputs/` ([empirical_validation_summary.csv](stochastic_outputs/empirical_validation_summary.csv), [planting_validation.csv](stochastic_outputs/planting_validation.csv), [hybrid_dual_species_validation.csv](stochastic_outputs/hybrid_dual_species_validation.csv), [hybrid_empirical_validation.csv](stochastic_outputs/hybrid_empirical_validation.csv)).

---

## How Minecraft spreads mushrooms

Per the Minecraft Wiki ([Mushroom § Spread](https://minecraft.wiki/w/Mushroom#Spread) and [Tick § Random tick](https://minecraft.wiki/w/Tick#Random_tick)), mushroom growth follows five local rules:

1. **Random checks**: Every game tick, `3` blocks (`randomTickSpeed = 3`) are picked at random in each `16×16×16` (`4096`-block) chunk section.
2. **4% spread chance**: A picked mushroom has a `1 in 25` (`4%`) chance to try spreading.
3. **Local crowding limit**: If **5 or more** mushrooms of the **same colour** already sit in the `9×9×3` box around it, it stops spreading.
4. **4-step 3D random walk**: Starting at the parent, the game takes 4 tiny random steps left/right/forward/back (`-1, 0, +1`) and **up/down** (`-1, 0, +1`, with `0` half the time). On a flat floor, stepping up or down fails immediately, so **50% of steps are rejected vertically** (giving an effective ~2% success rate per check) and new mushrooms bunch up near their parent (**49.2%** land in the 8 touching blocks vs. `10%` if spread were uniform).
5. **Valid landing block**: The final block must be empty air above a solid block, with light `≤ 12` (or on mycelium, podzol, or nylium).

![9x9 spatial spread heatmap](stochastic_outputs/spread_rules_9x9_heatmap.png)

---

## How the simulation works

Instead of stepping through every empty tick one by one, [mushroom_sim.py](mushroom_sim.py) jumps directly from one spread attempt to the next:

1. Find all mushrooms that currently have fewer than 5 **same-colour** mushrooms in their `9×9` box.
2. Each eligible mushroom attempts to spread at rate:


```math
\lambda = \frac{\text{randomTickSpeed}\times 0.04}{4096}\quad \text{attempts per tick}
```


3. Sample the waiting time to the next attempt, pick one eligible mushroom at random, and run the 4-step vanilla 3D random walk (`dx, dz ∈ {-1, 0, +1}`, `dy = nextInt(2) - nextInt(2)`).
4. On a flat floor, only `dy = 0` cells that are inside the farm and empty air (`grid[x, z] == 0`) are accepted. In mixed farms, red and brown track separate `9×9` crowding counts while still blocking each other as non-air blocks.
5. Repeat until `50,000` ticks pass or every mushroom reaches its crowding limit.

---

## How we search for the best layout

[2310.ipynb](2310.ipynb) uses **Gaussian-process Bayesian optimisation** (`scikit-learn` + `scipy`) to find the best `(count, spacing)` layout without brute-forcing every combination:

- **What we optimise**: 

$$
\text{Average new mushrooms} - c \times (\text{Starters}) - \rho \times (\text{Variability})
$$

- **Smart map**: A Matérn 5/2 Gaussian process predicts both the expected score and the uncertainty for every untested layout.
- **Picking the next test**: Expected Improvement picks whichever untested layout has the best chance of beating our current record.
- **Fair final check**: The top candidates are re-run on `200` brand-new random seeds so a lucky simulation run cannot skew the recommendation.

---

## Automated Minecraft server scripts (RCON)

Three RCON script suites are included for live server testing:

- **[Rcon_opti/](Rcon_opti/README.md)** — 6-step single-colour validation workflow (reset + glass border → forceload → plant → wait exact `50,000` game ticks & count via `fill ... replace` → export logger events).
- **[Rcon_hybrid/](Rcon_hybrid/README.md)** — 6-step mixed **Red + Brown** workflow with presets `--preset best` (`25R+25B, s=6`), `--preset max` (`36R+36B, s=5`), and `--preset asymmetric` (`36R+25B, s=6`).
- **[RCON/optimised.py](RCON/optimised.py)** — original standalone planting script (`python RCON/optimised.py --dry-run` to preview).

Example for the validated mixed `Preset Best` layout:

```powershell
python -m pip install mcrcon
$env:RCON_PASSWORD = "2310"  # replace with your server password
python Rcon_hybrid/optimised.py --preset best --dry-run
python Rcon_hybrid/optimised.py --preset best
```

---

## Project overview

| Stage | What it does | Where / Tool |
|---|---|---|
| 1 | Vanilla rules & `9×9` landing heatmap (Section 1) | [2310.ipynb](2310.ipynb) (`seaborn`, `matplotlib`) |
| 2 | Single-colour & mixed-colour farm simulator | [mushroom_sim.py](mushroom_sim.py) (`numpy`) |
| 3 | Live Paper-server data collection (`54` runs, `1,274` events) | Java `MushroomLogger` + [Rcon_opti/](Rcon_opti/README.md) + [Rcon_hybrid/](Rcon_hybrid/README.md) |
| 4 | Smart layout search (Gaussian-process Bayesian optimisation) | `scikit-learn` + `scipy.stats.norm` |
| 5 | Statistical checks against live server runs (`46` single + `8` mixed) | `scipy.stats` (`ttest_ind`, `chisquare`) + `pandas` |
| 6 | Proof of the 4% spread chance & ring clustering (Appendix A) | [2310.ipynb](2310.ipynb) (`numpy`, `scipy`, `matplotlib`) |

---

## Setup and dependencies

### 1. Clone the repository

```bash
git clone https://github.com/shadow00375/mc-mushroom-prop-farm-opt-model.git
cd mc-mushroom-prop-farm-opt-model
```

### 2. Install Python dependencies

Using a virtual environment (Python 3.10+) is recommended:

```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

python -m pip install numpy pandas matplotlib seaborn scipy scikit-learn ipykernel
```

If you also want to run the live Minecraft server automation scripts (`Rcon_opti/`, `Rcon_hybrid/`, `RCON/`):

```bash
python -m pip install mcrcon
```

### 3. Run the notebook

Open [2310.ipynb](2310.ipynb) in VS Code, JupyterLab, or Jupyter Notebook with the repository root as the working directory, select your Python environment, and run the cells from top to bottom. Core simulation and optimisation helpers live in [mushroom_sim.py](mushroom_sim.py) so each notebook cell stays short and easy to read.

---

## Scope and limitations

- The simulator models a flat, single-level rectangular farm (mycelium/podzol/nylium or light `≤ 12`). Building stepped/sloped farms is not modelled as it is unrealistic in normal gameplay.
- Chunks are assumed to stay loaded at a steady `randomTickSpeed` (enforced in our live server tests using `forceload` and exact in-game `gametime` polling).
- The starter-mushroom cost (`c`) and variability penalty (`ρ`) are preference weights rather than Minecraft constants; Section 4 of [2310.ipynb](2310.ipynb) shows how the best layout changes across `c ∈ {0.0, 0.25, 0.5, 1.0}`.

---

## License

This project's code, notebook, plugin source, scripts, and logged CSV datasets are released under the [MIT License](LICENSE) — Copyright (c) 2026 YUNG Ho Yin and FU Hui Yee. No Minecraft or Paper server binaries are distributed in this repository.

> *NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.*
