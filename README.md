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
4. What governs spread distance and direction? → **lineage and displacement analysis of logger data**

---

## Stochastic propagation model

The notebook uses a discrete-event (Gillespie-style) spatial model rather than a mean-field ODE. The state is the set of occupied plantable cells on a same-level farm.

At each simulation step:

1. A mushroom is eligible to spread when its local 9×9 neighbourhood contains fewer than five mushrooms. The vertical dimension is fixed in the current same-level approximation.
2. The per-mushroom attempt rate is approximated from the vanilla random-tick rule:

   $\lambda = \frac{\texttt{randomTickSpeed}\times 0.04}{4096}\quad \text{attempts per tick}$

   where 4096 is the number of blocks in a 16×16×16 chunk section.
3. The next attempt is sampled from an exponential waiting-time distribution with rate $(N_\text{eligible}\lambda)$. An eligible source is then selected uniformly.
4. A four-step local random walk proposes a target. Occupied/out-of-bounds targets cause the attempt to fail, while a valid final target receives a new mushroom.
5. The process repeats until the time horizon or until all sources are density-capped.

Repeating the simulation with different seeds gives harvest distributions, quantiles, and risk measures instead of a single misleading average. `FarmConfig` exposes the horizon, tick speed, density cap, and other assumptions so they can be calibrated against server logs.

---

## Planting optimisation

Random Forest is not used for the optimisation task. Instead, `2310.ipynb` uses **Bayesian optimisation with a Gaussian-process (GP) surrogate**:

- **Decision variables:** initial mushroom count and square-grid spacing.
- **Simulation objective:** expected net new mushrooms, minus a configurable planting cost and a penalty for outcome variability.
- **Surrogate:** a Matérn 5/2 GP predicts the objective and its uncertainty for unevaluated designs.
- **Acquisition rule:** Expected Improvement selects the next planting design to simulate.
- **Validation:** shortlisted designs are rerun on fresh seeds; the recommendation is based on this independent validation rather than on the optimisation samples alone.

This is appropriate because each design evaluation is noisy and relatively expensive. The GP searches for a better planting policy; it does not try to predict an intrinsically random individual direction or displacement.

---

## Validated result and RCON planting

With the default `31×31` farm, `50,000`-tick horizon, approximate random-tick rate, planting cost `1.0`, and risk aversion `0.05`, the fresh-seed validation selected **31 initial mushrooms at 6-block spacing**.

| Quantity | Validated result |
|---|---:|
| Mean final mushroom count | **75.72** |
| 95% Monte Carlo CI for the mean final count | **±1.08** |
| Mean net new mushrooms (after subtracting the 31 planted) | **44.72** |
| 10th–90th percentile final count | **68–82** |
| Risk-adjusted objective | **13.445** |

For comparison, the `(9 initial, 2-block spacing)` baseline remained at 9 mushrooms because its local density cap prevented spreading; its objective was `−9.000`. The recommended design therefore improved the objective by about **22.44 units** under this objective. This comparison primarily demonstrates the benefit of avoiding overcrowding, not a guaranteed real-server yield multiplier.

Expected Improvement has a different role: it is the acquisition score that tells Bayesian optimisation which unevaluated design is most promising. A high value can reflect a high predicted objective, high uncertainty, or both. It is not a promised harvest increase. The best optimisation-sample score was `12.423` at `(29, 6)`, while independent fresh-seed validation preferred `(31, 6)` with `13.445`; using fresh seeds reduces winner's-curse bias from noisy simulations.

The recommended layout uses simulation cells `x,z ∈ {0, 6, 12, 18, 24, 30}` in a `6×6` grid, omitting `(0, 0)`, `(30, 0)`, `(0, 30)`, `(24, 30)`, and `(30, 30)`, for 31 positions. The [RCON/optimised.py](RCON/optimised.py) script maps simulation cell `(0, 0)` to world origin `(0, -60, 0)` by default and places red mushrooms at the resulting positions. It only places the initial layout; it does not guarantee the simulated harvest.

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
| 6 | Lineage reconstruction to study family trees and displacement distribution | pandas + networkx |
| 7 | 9×9 heatmap of spread around a source mushroom | matplotlib |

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
