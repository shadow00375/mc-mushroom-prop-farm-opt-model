# Rcon_hybrid: Dual-Species (Red + Brown) Interleaved Validation Workflow

Mirrors `Rcon_opti/` while extending it to **interleaved Red + Brown mushroom farms** from Section 5 of `2310.ipynb`. Because vanilla Minecraft's `9×9×3` density cap (`< 5`) counts only same-type mushrooms, red and brown grids can be interleaved on the same `31×31` farm with a body-centred half-spacing shift `(s // 2, s // 2)`.

## Validated Presets (`31×31` farm, `50,000` ticks, vanilla 3D-walk model)

| Preset | Flag | Initial (`R + B`) | Spacing | Expected Final | Expected Net New | Notes |
|---|---|---:|---:|---:|---:|---|
| `best` *(default)* | `--preset best` | `25 + 25` (`50`) | `6` | **88.73 ± 0.93** | **38.73** | Best risk-adjusted (`obj_c05 = 13.40`) |
| `max` | `--preset max` | `36 + 36` (`72`) | `5` | **120.26 ± 0.85** | **48.26** | Max raw harvest (`obj_c00 = 47.95`) |
| `asymmetric` | `--preset asymmetric` | `36 + 25` (`61`) | `6` | **104.79** | **43.79** | `6×6` Red + `5×5` interior Brown |

You can also pass custom counts: `--red 24 --brown 24 --spacing 6`.

## Step-by-Step Usage (run from project root)

```powershell
$env:RCON_HOST = "localhost"
$env:RCON_PORT = "25575"
$env:RCON_PASSWORD = "your-password"

# Step 1: Read-only server check
python Rcon_hybrid/serverstatuscheck.py

# Step 2: Reset farm plane and build glass border
python Rcon_hybrid/clear_mushroom.py --apply

# Step 3: Forceload the farm chunks
python Rcon_hybrid/forceload.py add

# Step 4: Plant interleaved Red + Brown layout (preview first with --dry-run)
python Rcon_hybrid/optimised.py --preset best --dry-run
python Rcon_hybrid/optimised.py --preset best

# Step 5: Wait for 50,000 actual game ticks, count & clear both species separately
python Rcon_hybrid/finish_validation.py --run-id YOUR_RUN_ID --wait

# Step 6: Re-export both RED_MUSHROOM and BROWN_MUSHROOM logger events after flush
python Rcon_hybrid/write_tick.py --run-id YOUR_RUN_ID
```

## Outputs

```text
Rcon_hybrid/hybrid_runs/<run_id>/manifest.json
Rcon_hybrid/hybrid_runs/<run_id>/events.csv
Rcon_hybrid/hybrid_runs/summary.csv
```

## Live Server Verification (`Preset Best`, `n = 8` replicates)

Eight completed `50,000`-tick runs in `hybrid_runs/Preset Best/summary.csv` confirmed the Section 5 prediction out-of-sample:
- **Empirical final total**: **88.12** (SD 8.29, Red `43.75` + Brown `44.38`, `305/305` logger events in-bounds) vs. **88.73** predicted (`Welch t = -0.20`, **`p = 0.84`**).
- **Red vs. Brown symmetry**: `+18.75` vs. `+19.38` new mushrooms (`p = 0.83`).
- **Real-world gain**: `+38.12` net new mushrooms (**+87%** over single-species `(24, 6)` and **+75%** over `(31, 6)` on the exact same `31×31` farm).
