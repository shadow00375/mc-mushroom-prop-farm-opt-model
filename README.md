# Minecraft Mushroom Propagation Modelling

A data-driven study of mushroom spread in Minecraft, combining a **stochastic spatial simulation**, Monte Carlo uncertainty estimates, empirical data collection, and planting-design optimisation.

---

## Table of Contents

- [Motivation](#motivation)
- [Stochastic propagation model](#stochastic-propagation-model)
- [Planting optimisation](#planting-optimisation)
- [Validated result and RCON planting](#validated-result-and-rcon-planting)
- [What We Do](#what-we-do)
- [Running the notebook](#running-the-notebook)
- [Scope and limitations](#scope-and-limitations)

---

## Motivation

Mushroom propagation in Minecraft is governed by a small set of local rules:

- A mushroom is triggered by a **random tick**.
- It has a **4% chance** to attempt a spread on each random tick.
- The target must be air, above a solid block, and satisfy light/block-type conditions.
- **Local density cap:** if there are already **five or more same-type mushrooms within a 9×9×3 region**, spreading stops.

These rules make each run different: a single deterministic growth curve cannot describe the range of possible harvests. Our project therefore asks:

1. What is the distribution of growth and harvest outcomes? → **stochastic simulation + Monte Carlo**
2. What does the actual spread look like? → **real-game data collection**
3. Which initial planting count and spacing give the best risk-adjusted yield? → **Gaussian-process Bayesian optimisation**
4. What governs spread distance and direction? → **displacement & 9×9 heatmap analysis of logger data**

---

## Stochastic propagation model

The notebook uses a discrete-event (Gillespie-style) spatial model rather than a mean-field ODE. The state is the set of occupied plantable cells on a same-level farm.

At each simulation step:

1. A mushroom is eligible to spread when its local 9×9 neighbourhood contains fewer than five mushrooms. The vertical dimension is fixed in the current same-level approximation.
2. The per-mushroom attempt rate is approximated from the vanilla random-tick rule:

   $\lambda = \frac{\texttt{randomTickSpeed}\times 0.04}{4096}\quad \text{attempts per tick}$

   where 4096 is the number of blocks in a 16×16×16 chunk section.
3. The next attempt is sampled from an exponential waiting-time distribution with rate $(N_\text{eligible}\lambda)$. An eligible source is then selected uniformly.
4. A four-step local **3D random walk** proposes a target matching vanilla `MushroomBlock.randomTick`: `dx, dz ∈ {-1, 0, +1}` uniformly and `dy = nextInt(2) - nextInt(2) ∈ {-1, 0, +1}` with probabilities `(1/4, 1/2, 1/4)`. On a flat same-level farm, only `dy = 0` is both empty and above a solid block, so 50% of steps fail vertically. Occupied/out-of-bounds targets also cause the attempt to fail, while a valid final target receives a new mushroom.
5. The process repeats until the time horizon or until all sources are density-capped.

Repeating the simulation with different seeds gives harvest distributions, quantiles, and risk measures instead of a single misleading average. `FarmConfig` exposes the horizon, tick speed, density cap, and other assumptions so they can be calibrated against server logs.

---

## Planting optimisation

`2310.ipynb` uses **Bayesian optimisation with a Gaussian-process (GP) surrogate**:

- **Decision variables:** initial mushroom count and square-grid spacing.
- **Simulation objective:** expected net new mushrooms, minus a configurable planting cost and a penalty for outcome variability.
- **Surrogate:** a Matérn 5/2 GP predicts the objective and its uncertainty for unevaluated designs.
- **Acquisition rule:** Expected Improvement selects the next planting design to simulate.
- **Validation:** shortlisted designs are rerun on fresh seeds; the recommendation is based on this independent validation rather than on the optimisation samples alone.

This is appropriate because each design evaluation is noisy and relatively expensive. The GP searches for a better planting policy; it does not try to predict an intrinsically random individual direction or displacement.

---

## Validated result and empirical calibration

### Empirical validation on a live Paper server (46 replicates, 969 events)

Controlled isolated replicates (`50,000` actual game ticks each, glass boundary at `x/z = -1` and `31`, `randomTickSpeed = 3`) were collected via `Rcon_opti/` and `MushroomLogger` for `(24, 6)` (`n = 23` runs, `468` logged events) and `(31, 6)` (`n = 23` runs, `501` logged events). Comparing our vanilla flat-farm simulator (`dy = nextInt(2) - nextInt(2)`, zero fitted parameters) against the live server:

| Design | Empirical Server (`n = 23`) | Vanilla 3D Model (`n = 500`) | Model vs Empirical (`p`-value) |
|---|---:|---:|---:|
| **(24, 6)** mean final (SD) | **44.35** (5.39) | **43.81** (4.74) | `p = 0.60` (pass) |
| **(31, 6)** mean final (SD) | **52.78** (3.91) | **53.48** (4.92) | `p = 0.52` (pass) |
| Mean spread distance | **1.839** blocks | **1.894** blocks | Ring clustering $\chi^2 = 6.94$ (pass) |
| Spread chance per tick | **3.98%** (95% CI `3.77–4.19%`) | **4.00%** (`1/25`) | Consistent with vanilla `4%` |

### Updated Bayesian optimisation result (validated 3D model)

Because the true 50,000-tick return per planted mushroom is `0.69–0.90` (`< 1.0`), the earlier `PLANTING_COST = 1.0` makes every design negative over 50,000 ticks. With `PLANTING_COST = 0.5` and `RISK_AVERSION = 0.05`, fresh-seed validation (`200` seeds) selected **`(36, 5)`** (36 initial mushrooms at 5-block spacing, `x, z ∈ {2, 7, 12, 17, 22, 27}`), which avoids the `9×9` density cap (`spacing = 5 > 4`) while keeping a 2–3 block buffer from the glass walls:

| Quantity | Validated `(36, 5)` | Interior `(25, 6)` | Previous `(31, 6)` |
|---|---:|---:|---:|
| Mean final mushroom count | **61.58 ± 0.70** | 45.14 | 53.43 |
| Mean net new mushrooms | **25.58** | 20.14 | 22.43 |
| 10th–90th percentile final count | **55–67** | 39–51 | 46–61 |
| Risk-adjusted objective (`c = 0.5, ρ = 0.05`) | **7.324** | **7.38** | 6.658 |

Notice also the geometric boundary cliff at spacing 6: `n ≤ 25` fits in a `5×5` interior grid (`x, z ∈ {3, 9, 15, 21, 27}`, `~0.81` new/seed), whereas `n ≥ 26` forces a `6×6` wall-touching grid (`~0.69–0.74` new/seed). Both `(36, 5)` and `(25, 6)` outperform `(31, 6)` under `c = 0.5`, and can be tested directly on the server with `Rcon_opti/optimised.py --count 36 --spacing 5` or `--count 25 --spacing 6`.

### Dual-species hybrid model (Red + Brown interleaved)

Because vanilla Minecraft's `9×9×3` density cap (`< 5`) counts **only same-type mushrooms**, red and brown mushrooms can be interleaved on the same `31×31` farm with a body-centred half-spacing offset (`(s // 2, s // 2)`), competing only for physical block occupancy. Section 5 of `2310.ipynb` builds this dual-species simulator and BO on top of the validated 3D model without modifying the single-species results (`200` fresh seeds):

| Design (`Red + Brown`, spacing) | Total initial | Mean final | Mean net new | `new / n_init` | Objective (`c = 0.5`) | Objective (`c = 0.0`) |
|---|---:|---:|---:|---:|---:|---:|
| **Dual `(25 + 25, s = 6)`** *(best risk-adjusted)* | 50 | **88.73 ± 0.93** | **38.73** | **0.775** | **13.396** | 38.396 |
| Dual `(36 + 25, s = 6)` *(asymmetric)* | 61 | 104.79 | 43.79 | 0.718 | 12.952 | 43.452 |
| **Dual `(36 + 36, s = 5)`** *(max total yield)* | 72 | **120.26 ± 0.85** | **48.26** | 0.670 | 11.947 | **47.947** |
| Single `(25, 6)` *(reference)* | 25 | 45.26 | 20.26 | 0.810 | 7.517 | 20.017 |
| Single `(36, 5)` *(reference)* | 36 | 61.62 | 25.62 | 0.712 | 7.376 | 25.376 |

Interleaving red and brown nearly doubles farm output on the exact same `31×31` footprint (+78% on the `c = 0.5` objective with `(25+25, s=6)`, and +88% raw net harvest with `(36+36, s=5)`).

#### Out-of-sample live server validation (`Preset Best`: `25R + 25B, s = 6`, `n = 8` runs)

Eight isolated `50,000`-tick server replicates were run using [Rcon_hybrid/](Rcon_hybrid/README.md) (`305` new mushrooms, `305/305` logged in-bounds in `mushroom_spread_20261215_113418.csv`) to test the hybrid model out-of-sample:

| Metric | **Empirical Server (`n = 8`)** | **Hybrid 3D Model (`n = 200`)** | Agreement |
|---|---:|---:|---|
| **Final Total (`R + B`)** | **88.12** (SD 8.29, 95% CI `[82.38, 93.87]`) | **88.73** (SD 6.68) | Diff `-0.61` (`t = -0.20`, **`p = 0.84`**) |
| **Net New Total** | **38.12** (Red `18.75`, Brown `19.38`) | **38.73** | Red vs Brown symmetry `p = 0.83` |
| **Yield per Seed (`new / 50`)** | **0.762** | **0.775** | Confirms ~4–5% non-air cross-species blocking |
| **Objective (`c = 0.5, ρ = 0.05`)** | **12.711** | **13.396** | **+87%** more new yield than `(24, 6)` (`20.35`) |

Diagnostics and tables are saved to `stochastic_outputs/hybrid_dual_species.png`, `stochastic_outputs/hybrid_dual_species_validation.csv`, and `stochastic_outputs/hybrid_empirical_validation.csv`.

The original [RCON/optimised.py](RCON/optimised.py) script maps simulation cell `(0, 0)` to world origin `(0, -60, 0)` by default and places red mushrooms at the resulting positions. It only places the initial layout; it does not guarantee the simulated harvest.

Preview the complete 33-command workflow—one status check, one chunk-loading command, and 31 placements—without connecting to the server:

```powershell
python RCON/optimised.py --dry-run
```

Install the RCON client and apply the layout to the running server:

```powershell
python -m pip install mcrcon
$env:RCON_PASSWORD = "2310"  # replace with the server password
python RCON/optimised.py
```

Live execution runs `list` to check the server, forceloads the complete planting rectangle, and then places the mushrooms. The chunks remain loaded until the forceload is removed; use `--no-forceload` only when the farm is already loaded. The script does not clear existing blocks automatically.

The script defaults to `setblock ... keep`, so it will not overwrite non-air blocks. Use `--replace` only when overwriting is intentional. `--origin-x`, `--origin-y`, and `--origin-z` can relocate the layout; `--mushroom brown` selects brown mushrooms. Ensure the target cells have suitable supporting blocks and light before running an experiment.

---

## What We Do

| Stage | What | Tool |
|---|---|---|
| 1 | Stochastic discrete-event spatial simulation and Monte Carlo harvest distributions | Python (NumPy) |
| 2 | Automated data collection on a Paper server | Java plugin + RCON |
| 3 | Timestamp → tick conversion using live server tick rate | Python + RCON |
| 4 | Gaussian-process Bayesian optimisation of initial count and spacing | NumPy (Matérn 5/2 GP + Expected Improvement) |
| 5 | Independent-seed validation and risk-adjusted planting recommendation | NumPy + pandas |
| 6 | Empirical verification of the 4% spread rule and 9×9 spatial clustering heatmap (Appendix A) | NumPy + matplotlib |
| 7 | Dual-species interleaved (Red + Brown) hybrid modelling & `Rcon_hybrid/` validation workflow | NumPy + RCON |

The logger CSV files remain in `Server/plugins/MushroomLogger/`. The simulation can run without a CSV; the logged data are used for separate empirical checks and for calibrating the model assumptions.

---

## Running the notebook

Open `Workspace.code-workspace` from the Desktop, then open `2310.ipynb` in the `D:/Github/Minecraft_Mushroom_Propagation_Modelling` folder. Run the cells from top to bottom with the project folder as the working directory.

The main Python dependencies are:

```text
numpy
pandas
matplotlib
```

The GP and Expected Improvement calculations are implemented with NumPy, so no separate machine-learning package is required. For a local Python environment, install the dependencies with:

```powershell
python -m pip install numpy pandas matplotlib
```

The notebook saves its optimisation figure and summary tables under `stochastic_outputs/`. Change `FarmConfig`, the design ranges, or the objective weights in the configuration cell to explore another farm.

---

## Scope and limitations

- The simulator currently models a same-level, fully plantable rectangular farm. It does not reproduce every block-light, support, biome, chunk-loading, or vertical-placement rule.
- The exponential random-tick rate is an approximation. Estimate an effective rate from controlled logger experiments before treating the output as a server-specific forecast.
- The planting-cost and risk-aversion weights define the objective; they are not Minecraft constants. Change them to represent the desired harvest-versus-cost trade-off.
- Bayesian optimisation finds a good design within the specified search space and simulation budget. It does not prove a global optimum outside that space or guarantee a particular stochastic harvest.
