# Rcon_opti: original-style, step-by-step Monte Carlo validation

This folder mirrors the original `RCON/` workflow while keeping every original
script unchanged. The clean-validation additions prevent mixed layouts, unknown
active time, out-of-bounds spread, and unreliable final-count inference.

## Original scripts and their clean-validation counterparts

| Original workflow | `Rcon_opti` script | Purpose |
|---|---|---|
| `serverstatuscheck.py` | `serverstatuscheck.py` | Step 1: read-only server/RCON checks |
| `clear_mushroom.py` | `clear_mushroom.py` | Step 2: bounded reset and glass border |
| `forceload.py` | `forceload.py` | Step 3: load only the farm chunks |
| `mushroomplacing.py` / `optimised.py` | `optimised.py` | Step 4: plant 24 or 31 and create the run manifest |
| No equivalent | `finish_validation.py` | Step 5: actual-time completion, authoritative count, cleanup |
| `write_tick.py` | `write_tick.py` | Step 6: run-specific event/tick post-processing |

`validation_common.py` contains shared coordinates, layout generation, manifest,
and CSV functions. `finish_validation.py` is the additional step required to
measure the endpoint cleanly; the original workflow did not have it.

## Setup

Use a dedicated experimental server/area. Install the RCON client and set the
same connection values used by the original scripts, preferably through
environment variables:

```powershell
python -m pip install mcrcon
$env:RCON_HOST = "localhost"
$env:RCON_PORT = "25575"
$env:RCON_PASSWORD = "your-password"
```

Run every command below from the project root.

## Step 1 — Check the server

```powershell
python Rcon_opti/serverstatuscheck.py
```

This runs `list`, `tps`, `gamerule randomTickSpeed`, `time query gametime`, and
`forceload query` without changing the server.

## Step 2 — Clear and prepare the farm

```powershell
# Preview only
python Rcon_opti/clear_mushroom.py

# Apply the reset
python Rcon_opti/clear_mushroom.py --apply
```

The reset pauses random ticks temporarily, clears the plane, and builds a glass
ring at `x/z=-1` and `x/z=31`. This makes the notebook's finite `31×31` boundary
physical. **Warning:** `--apply` replaces every block at `y=-60` in the default
`-4..34` x/z reset rectangle. Use a dedicated experimental area.

This script no longer force-loads chunks: that is deliberately the next,
separate step, matching the original workflow.

## Step 3 — Forceload the validation farm

```powershell
# Preview the exact command
python Rcon_opti/forceload.py add --dry-run

# Forceload the farm and its one-cell border
python Rcon_opti/forceload.py add

# Optional check
python Rcon_opti/forceload.py query
```

Unlike the original large chunk rectangle, this covers only the validation
farm. Keep this active for the entire replicate.

## Step 4 — Plant the selected optimised layout

Use `--count 24` to reproduce the original RCON/README experiment or `--count
31` for the latest saved notebook recommendation.

```powershell
python Rcon_opti/optimised.py --count 24 --dry-run
python Rcon_opti/optimised.py --count 24
```

The script performs a final mushroom-only residual check, verifies every
`setblock` response, and records actual `time query gametime`. It creates:

```text
Rcon_opti/validation_runs/<run_id>/manifest.json
```

It does not invoke the forceload step automatically. Do not use the original
planting or clearing scripts while a replicate is running.

## Step 5 — Finish and count at actual game time

Copy the run ID printed by Step 4:

```powershell
python Rcon_opti/finish_validation.py --run-id YOUR_RUN_ID --wait
```

The finish script:

1. Polls actual game time until start + 50,000 ticks.
2. Sets `randomTickSpeed=0` temporarily.
3. Records the actual end game time and any small polling overshoot.
4. Uses `fill ... air replace <mushroom>` to count and clear the exact final
   population inside the boundary.
5. Removes the farm forceload and restores `randomTickSpeed=3`.
6. Appends the replicate to `validation_runs/summary.csv` and exports its
   currently available logger events.

If `--keep-forceload` was supplied, remove it explicitly afterward:

```powershell
python Rcon_opti/forceload.py remove
```

## Step 6 — Post-process the run's logger events

The logger flushes periodically, so its event count is diagnostic rather than
the authoritative yield. After it has flushed, or after the server stops, run:

```powershell
python Rcon_opti/write_tick.py --run-id YOUR_RUN_ID
```

This writes `events.csv` containing only the selected run's in-bounds events.
Each event's tick is explicitly labelled as **interpolated between actual RCON
start/end game-time anchors**. It is not represented as an exact plugin game
timestamp.

## Replicates

Repeat Steps 2–5 independently for every replicate. Do not mix layouts within a
CSV analysis, change settings mid-run, restart the server mid-run, or replace
actual game time with wall-clock `20*T`. A practical first target is at least 10
replicates per design.

Existing model references:

- 24 at spacing 6: mean final **61.92**, mean new **37.92** (original seed).
- 31 at spacing 6: mean final **75.72**, mean new **44.72** (latest saved notebook).

These use different random seeds. For a fair model comparison, first evaluate
both designs under the same notebook configuration, then run independent game
replicates for both designs.

## Outputs

```text
Rcon_opti/validation_runs/<run_id>/manifest.json
Rcon_opti/validation_runs/<run_id>/events.csv
Rcon_opti/validation_runs/summary.csv
```

The RCON block count is authoritative for final yield. Logger events remain
useful for lineage, displacement, and timing diagnostics.
