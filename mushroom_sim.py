"""Core simulation, layout, GP Bayesian optimisation, and data loaders for 2310.ipynb.

Implements vanilla Minecraft MushroomBlock.randomTick on a flat 31x31 farm:
- Random-tick rate: randomTickSpeed * spread_chance / 4096
- Same-type 9x9 density cap (< 5)
- 4-step 3D random walk: dx, dz in {-1, 0, +1}, dy = nextInt(2) - nextInt(2)
  (on a flat farm only dy == 0 is both air and above a solid supporting block)
- Dual-species (Red + Brown) mode: independent 9x9 caps, shared non-air occupancy
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern


@dataclass(frozen=True)
class FarmConfig:
    width: int = 31
    depth: int = 31
    horizon_ticks: int = 50_000
    random_tick_speed: float = 3.0
    spread_chance: float = 0.04
    blocks_per_section: int = 4096
    density_cap: int = 5
    density_radius: int = 4
    walk_steps: int = 4

    @property
    def spread_rate_per_tick(self) -> float:
        return self.random_tick_speed * self.spread_chance / self.blocks_per_section


DEFAULT_CONFIG = FarmConfig()


# ----- Planting layouts -----
def _make_grid_with_shift(
    n_initial: int,
    spacing: int,
    origin_shift=(0, 0),
    center_extent: int | None = None,
    config: FarmConfig = DEFAULT_CONFIG,
):
    n_initial, spacing = int(n_initial), int(spacing)
    if n_initial < 1 or spacing < 1:
        raise ValueError("n_initial and spacing must be positive integers")

    side = math.ceil(math.sqrt(n_initial))
    centre = (side - 1) / 2
    slots = sorted(
        [(ix, iz) for iz in range(side) for ix in range(side)],
        key=lambda p: (
            max(abs(p[0] - centre), abs(p[1] - centre)),
            abs(p[0] - centre) + abs(p[1] - centre),
            p[1], p[0],
        ),
    )[:n_initial]

    extent = (side - 1) * spacing if center_extent is None else center_extent
    x0 = (config.width - 1 - extent) // 2 + origin_shift[0]
    z0 = (config.depth - 1 - extent) // 2 + origin_shift[1]
    coords = tuple((x0 + ix * spacing, z0 + iz * spacing) for ix, iz in slots)
    for x, z in coords:
        if not (0 <= x < config.width and 0 <= z < config.depth):
            raise ValueError(f"Coordinate {(x, z)} is outside {config.width}x{config.depth} farm")
    return coords


def make_initial_layout(n_initial: int, spacing: int, config: FarmConfig = DEFAULT_CONFIG):
    """Compact centred square-grid layout on the farm plane."""
    return _make_grid_with_shift(n_initial, spacing, config=config)


def make_dual_layout(n_red: int, n_brown: int, spacing: int, config: FarmConfig = DEFAULT_CONFIG):
    """Non-overlapping body-centred interleaved (red_coords, brown_coords) layout."""
    n_red, n_brown, spacing = int(n_red), int(n_brown), int(spacing)
    if n_brown == 0:
        return make_initial_layout(n_red, spacing, config), ()

    side_r, side_b = math.ceil(math.sqrt(n_red)), math.ceil(math.sqrt(n_brown))
    ext_r, ext_b = (side_r - 1) * spacing, (side_b - 1) * spacing
    shift = max(1, spacing // 2)

    if side_r == side_b:
        if spacing < 2 or ext_r + shift >= min(config.width, config.depth):
            raise ValueError("Symmetric dual layout does not fit without overlap")
        comb_ext = ext_r + shift
        red = _make_grid_with_shift(n_red, spacing, (0, 0), comb_ext, config)
        brown = _make_grid_with_shift(n_brown, spacing, (shift, shift), comb_ext, config)
    else:
        red = make_initial_layout(n_red, spacing, config)
        brown = make_initial_layout(n_brown, spacing, config)
        if set(red) & set(brown):
            comb_ext = max(ext_r, ext_b + shift)
            if comb_ext >= min(config.width, config.depth):
                raise ValueError("Asymmetric dual layout collides and cannot be shifted inside farm")
            red = _make_grid_with_shift(n_red, spacing, (0, 0), comb_ext, config)
            brown = _make_grid_with_shift(n_brown, spacing, (shift, shift), comb_ext, config)

    if set(red) & set(brown):
        raise ValueError("Overlapping dual layout")
    return red, brown


# ----- Vanilla 4-step 3D random walk on a flat farm -----
def propose_target(source, grid, rng, config: FarmConfig = DEFAULT_CONFIG):
    """Vanilla MushroomBlock.randomTick 4-step walk (only dy == 0 is valid on a flat floor)."""
    cx, cz = source
    w, d = config.width, config.depth

    tx = cx + int(rng.integers(-1, 2))
    tz = cz + int(rng.integers(-1, 2))
    ty = int(rng.integers(0, 2)) - int(rng.integers(0, 2))
    for _ in range(config.walk_steps):
        if ty == 0 and 0 <= tx < w and 0 <= tz < d and grid[tx, tz] == 0:
            cx, cz = tx, tz
        tx = cx + int(rng.integers(-1, 2))
        tz = cz + int(rng.integers(-1, 2))
        ty = int(rng.integers(0, 2)) - int(rng.integers(0, 2))
    return (tx, tz) if (ty == 0 and 0 <= tx < w and 0 <= tz < d and grid[tx, tz] == 0) else None


# ----- Single-species & dual-species discrete-event simulators -----
def simulate_farm(
    n_initial: int,
    spacing: int,
    seed: int,
    config: FarmConfig = DEFAULT_CONFIG,
    record: bool = False,
    record_events: bool = False,
):
    """Run one single-species discrete-event stochastic realisation."""
    rng = np.random.default_rng(int(seed))
    w, d, r, cap = config.width, config.depth, config.density_radius, config.density_cap
    rate = config.spread_rate_per_tick

    grid = np.zeros((w, d), dtype=np.int8)
    nearby = np.zeros((w, d), dtype=np.int16)
    occupied = []

    def add_mushroom(x, z):
        grid[x, z] = 1
        occupied.append((x, z))
        nearby[max(0, x - r):min(w, x + r + 1), max(0, z - r):min(d, z + r + 1)] += 1

    for x, z in make_initial_layout(n_initial, spacing, config):
        add_mushroom(x, z)

    initial_count = len(occupied)
    t, attempts, spreads = 0.0, 0, 0
    trajectory = [(0.0, initial_count)]
    events = []

    while t < config.horizon_ticks:
        active = [(x, z) for (x, z) in occupied if nearby[x, z] < cap]
        if not active:
            break
        wt = rng.exponential(1.0 / (len(active) * rate))
        if t + wt > config.horizon_ticks:
            break
        t += wt
        attempts += 1
        src = active[int(rng.integers(len(active)))]
        tgt = propose_target(src, grid, rng, config)
        if tgt is not None:
            add_mushroom(*tgt)
            spreads += 1
            if record_events:
                events.append((tgt[0] - src[0], tgt[1] - src[1]))
        if record:
            trajectory.append((t, len(occupied)))

    if record and trajectory[-1][0] < config.horizon_ticks:
        trajectory.append((float(config.horizon_ticks), len(occupied)))

    return {
        "n_initial": initial_count,
        "spacing": int(spacing),
        "final_count": len(occupied),
        "new_mushrooms": len(occupied) - initial_count,
        "attempts": attempts,
        "successful_spreads": spreads,
        "trajectory": np.asarray(trajectory, dtype=float),
        "events": events,
    }


def simulate_dual_farm(
    n_red: int,
    n_brown: int,
    spacing: int,
    seed: int,
    config: FarmConfig = DEFAULT_CONFIG,
):
    """Run one dual-species (Red + Brown) realisation with independent 9x9 caps and shared non-air occupancy."""
    rng = np.random.default_rng(int(seed))
    w, d, r, cap = config.width, config.depth, config.density_radius, config.density_cap
    rate = config.spread_rate_per_tick

    grid = np.zeros((w, d), dtype=np.int8)       # 0 = air, 1 = red, 2 = brown
    nearby_r = np.zeros((w, d), dtype=np.int16)
    nearby_b = np.zeros((w, d), dtype=np.int16)
    occ_r, occ_b = [], []

    def add_mushroom(x, z, species):
        grid[x, z] = species
        xs, zs = slice(max(0, x - r), min(w, x + r + 1)), slice(max(0, z - r), min(d, z + r + 1))
        if species == 1:
            occ_r.append((x, z))
            nearby_r[xs, zs] += 1
        else:
            occ_b.append((x, z))
            nearby_b[xs, zs] += 1

    red_init, brown_init = make_dual_layout(n_red, n_brown, spacing, config)
    for x, z in red_init:
        add_mushroom(x, z, 1)
    for x, z in brown_init:
        add_mushroom(x, z, 2)

    t = 0.0
    while t < config.horizon_ticks:
        active_r = [(x, z) for (x, z) in occ_r if nearby_r[x, z] < cap]
        active_b = [(x, z) for (x, z) in occ_b if nearby_b[x, z] < cap]
        n_active = len(active_r) + len(active_b)
        if n_active == 0:
            break
        wt = rng.exponential(1.0 / (n_active * rate))
        if t + wt > config.horizon_ticks:
            break
        t += wt
        pick = int(rng.integers(n_active))
        if pick < len(active_r):
            src, species = active_r[pick], 1
        else:
            src, species = active_b[pick - len(active_r)], 2
        tgt = propose_target(src, grid, rng, config)
        if tgt is not None:
            add_mushroom(*tgt, species)

    return {
        "n_red": int(n_red),
        "n_brown": int(n_brown),
        "n_initial": int(n_red + n_brown),
        "spacing": int(spacing),
        "final_red": len(occ_r),
        "final_brown": len(occ_b),
        "final_count": len(occ_r) + len(occ_b),
        "new_mushrooms": len(occ_r) + len(occ_b) - (n_red + n_brown),
    }


# ----- Monte Carlo evaluation -----
def evaluate_design(
    design,
    seeds,
    config: FarmConfig = DEFAULT_CONFIG,
    planting_cost: float = 0.5,
    risk_aversion: float = 0.05,
):
    n_initial, spacing = map(int, design)
    finals = np.asarray([simulate_farm(n_initial, spacing, int(s), config)["final_count"] for s in seeds], dtype=float)
    net_new = finals - n_initial
    sd = float(finals.std(ddof=1)) if len(finals) > 1 else 0.0
    return {
        "design": (n_initial, spacing),
        "n_initial": n_initial,
        "spacing": spacing,
        "mean_final": float(finals.mean()),
        "sd_final": sd,
        "mean_net_new": float(net_new.mean()),
        "p10_final": float(np.percentile(finals, 10)),
        "p90_final": float(np.percentile(finals, 90)),
        "objective": float(net_new.mean() - planting_cost * n_initial - risk_aversion * sd),
        "final_counts": finals,
    }


def evaluate_dual_design(
    n_red: int,
    n_brown: int,
    spacing: int,
    seeds,
    config: FarmConfig = DEFAULT_CONFIG,
    planting_cost: float = 0.5,
    risk_aversion: float = 0.05,
):
    finals = np.asarray([simulate_dual_farm(n_red, n_brown, spacing, int(s), config)["final_count"] for s in seeds], dtype=float)
    n_init = int(n_red + n_brown)
    net_new = finals - n_init
    sd = float(finals.std(ddof=1)) if len(finals) > 1 else 0.0
    return {
        "design": (int(n_red), int(n_brown), int(spacing)),
        "n_red": int(n_red),
        "n_brown": int(n_brown),
        "n_initial": n_init,
        "spacing": int(spacing),
        "mean_final": float(finals.mean()),
        "sd_final": sd,
        "mean_net_new": float(net_new.mean()),
        "new_per_seed": float(net_new.mean()) / n_init,
        "p10_final": float(np.percentile(finals, 10)),
        "p90_final": float(np.percentile(finals, 90)),
        "objective_c05": float(net_new.mean() - planting_cost * n_init - risk_aversion * sd),
        "objective_c00": float(net_new.mean() - risk_aversion * sd),
        "final_counts": finals,
    }


# ----- Gaussian-Process Bayesian Optimisation (scikit-learn + scipy) -----
def fit_gp(X_norm: np.ndarray, y: np.ndarray) -> GaussianProcessRegressor:
    """Fit a Matérn 5/2 GP surrogate with fixed length scales and observation noise."""
    kernel = Matern(length_scale=[0.25, 0.30], nu=2.5)
    gp = GaussianProcessRegressor(kernel=kernel, alpha=0.08, optimizer=None, normalize_y=True)
    return gp.fit(X_norm, y)


def expected_improvement(mean: np.ndarray, std: np.ndarray, best: float, xi: float = 0.01) -> np.ndarray:
    """Expected Improvement acquisition function using scipy.stats.norm."""
    imp = mean - best - xi
    safe_std = np.maximum(std, 1e-12)
    z = imp / safe_std
    ei = imp * norm.cdf(z) + safe_std * norm.pdf(z)
    return np.maximum(np.where(std > 1e-12, ei, np.maximum(imp, 0.0)), 0.0)


def run_bayesian_optimisation(
    all_designs: np.ndarray,
    initial_designs,
    eval_fn,
    n_iterations: int,
    lower: np.ndarray,
    upper: np.ndarray,
    obj_key: str = "objective",
):
    """Run GP + Expected Improvement over a discrete 2D design space."""
    def norm_x(pts):
        return (np.asarray(pts, dtype=float).reshape(-1, 2) - lower) / (upper - lower)

    history, evaluated = [], set()

    def record(design, iteration):
        key = tuple(map(int, design))
        row = eval_fn(key)
        row["x0"], row["x1"], row["iteration"] = key[0], key[1], iteration
        history.append(row)
        evaluated.add(key)
        return row

    for d in initial_designs:
        record(d, iteration=0)

    for it in range(1, n_iterations + 1):
        obs = pd.DataFrame(history)
        gp = fit_gp(norm_x(obs[["x0", "x1"]].to_numpy()), obs[obj_key].to_numpy())
        mu, sd = gp.predict(norm_x(all_designs), return_std=True)
        ei = expected_improvement(mu, sd, obs[obj_key].max())
        unseen = np.asarray([tuple(d) not in evaluated for d in all_designs])
        nxt = all_designs[int(np.argmax(np.where(unseen, ei, -np.inf)))]
        record(nxt, iteration=it)

    best_so_far = -np.inf
    for row in history:
        best_so_far = max(best_so_far, row[obj_key])
        row["best_so_far"] = best_so_far

    obs = pd.DataFrame(history)
    gp = fit_gp(norm_x(obs[["x0", "x1"]].to_numpy()), obs[obj_key].to_numpy())
    mu, sd = gp.predict(norm_x(all_designs), return_std=True)
    pred_table = pd.DataFrame({
        "x0": all_designs[:, 0],
        "x1": all_designs[:, 1],
        "gp_mean": mu,
        "gp_std": sd,
        "expected_improvement": expected_improvement(mu, sd, obs[obj_key].max()),
    })
    return history, pred_table, evaluated


# ----- Empirical data helpers -----
def load_single_validation(validation_dir: Path):
    def _load(folder):
        return pd.concat([pd.read_csv(f) for f in sorted((validation_dir / folder).glob("summary*.csv"))], ignore_index=True)
    return _load("24 Mushrooms"), _load("31 Mushrooms")


def load_logger_events(logger_dir: Path):
    dfs = []
    for folder in ("24 Mushroom Results", "31 Mushroom Results"):
        for f in sorted((logger_dir / folder).glob("*.csv")):
            dfs.append(pd.read_csv(f))
    df = pd.concat(dfs, ignore_index=True)
    df["dx"] = df["tgtX"] - df["srcX"]
    df["dz"] = df["tgtZ"] - df["srcZ"]
    df["dist"] = np.hypot(df["dx"], df["dz"])
    df["cheb"] = np.maximum(df["dx"].abs(), df["dz"].abs())
    return df


def build_9x9_prob(dxs, dzs):
    mat = np.zeros((9, 9), dtype=float)
    for dx, dz in zip(dxs, dzs):
        ix, iz = int(dx) + 4, int(dz) + 4
        if 0 <= ix < 9 and 0 <= iz < 9:
            mat[iz, ix] += 1.0
    total = mat.sum()
    return mat, (mat / total if total > 0 else mat)
