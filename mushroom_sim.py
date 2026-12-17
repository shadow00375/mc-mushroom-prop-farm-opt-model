"""Core simulation, layout, GP Bayesian optimisation, and data loaders for 2310.ipynb.

This module implements a discrete-event (Gillespie-style) spatial simulator of
vanilla Minecraft mushroom propagation (``MushroomBlock.randomTick``) on a flat,
bounded rectangular farm, together with Monte Carlo evaluation, Gaussian-process
Bayesian optimisation (using ``scikit-learn`` and ``scipy``), and empirical data
loaders for Paper-server validation runs.

Vanilla Minecraft Rules Modelled
--------------------------------
1. **Random-tick scheduling**: Every game tick, ``randomTickSpeed`` (default ``3``)
   blocks are chosen uniformly at random from each ``16×16×16`` (``4096``-block)
   chunk section.
2. **4% spread gate (``1/25``)**: When a mushroom is ticked, it passes an
   independent ``0.04`` probability gate before attempting to spread, giving a
   per-mushroom attempt rate of ``randomTickSpeed * 0.04 / 4096`` attempts/tick.
3. **Same-type ``9×9×3`` crowding limit**: If ``>= 5`` mushrooms of the **same
   colour** already occupy the ``9×9×3`` box centred on the source
   (``dx, dz ∈ [-4, +4]`` on a flat floor), the attempt aborts. Red and brown
   mushrooms are counted independently.
4. **4-step 3D random walk**: Starting at the source, Minecraft proposes a step
   ``(dx, dy, dz)`` with ``dx, dz ∈ {-1, 0, +1}`` uniformly and
   ``dy = nextInt(2) - nextInt(2) ∈ {-1, 0, +1}`` (probabilities ``1/4, 1/2, 1/4``),
   repeated ``4`` times. Whenever an intermediate candidate is empty air and
   valid, the walk advances; if the final candidate is valid, a new mushroom is
   placed there. On a flat farm, only ``dy == 0`` (50%) is both empty air and
   above a solid supporting block.
5. **Physical non-air blocking**: In dual-species mode, red and brown mushrooms
   track separate ``9×9`` crowding caps but share the same occupancy grid, so a
   mushroom of either colour blocks walk steps and landings into its cell.

Coordinate Convention
---------------------
Farm cells are integer ``(x, z)`` pairs with ``0 <= x < config.width`` and
``0 <= z < config.depth`` (default ``0..30`` on a ``31×31`` farm), matching
world coordinates offset from origin ``(0, -60, 0)`` in ``Rcon_opti/`` and
``Rcon_hybrid/``.

Quick Example
-------------
>>> from mushroom_sim import FarmConfig, simulate_farm, simulate_dual_farm
>>> res = simulate_farm(n_initial=25, spacing=6, seed=2310)
>>> dual = simulate_dual_farm(n_red=25, n_brown=25, spacing=6, seed=2310)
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
    """Immutable configuration of the flat rectangular mushroom farm and vanilla rules.

    Attributes
    ----------
    width : int
        Farm width along the X axis in blocks (default ``31``).
    depth : int
        Farm depth along the Z axis in blocks (default ``31``).
    horizon_ticks : int
        Simulation duration in Minecraft game ticks (default ``50_000``,
        equivalent to ~41.7 real minutes at 20 TPS).
    random_tick_speed : float
        Vanilla ``randomTickSpeed`` gamerule value (default ``3.0`` in Java Edition).
    spread_chance : float
        Per-random-tick probability that a mushroom attempts to spread
        (default ``0.04``, i.e. ``1/25``).
    blocks_per_section : int
        Number of blocks in a ``16×16×16`` chunk sub-section (``4096``).
    density_cap : int
        Maximum allowed same-colour mushrooms in the local neighbourhood before
        a source stops spreading (default ``5``; spreading requires ``nearby < 5``).
    density_radius : int
        Chebyshev half-width of the local crowding box (default ``4`` → ``9×9``).
    walk_steps : int
        Number of intermediate random-walk iterations in ``MushroomBlock.randomTick``
        (default ``4``, plus 1 initial proposal = up to 5 steps total).
    """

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
        """Expected spread attempts per eligible mushroom per game tick.

        Computed as ``random_tick_speed * spread_chance / blocks_per_section``
        (default ``3 * 0.04 / 4096 ≈ 2.93e-5`` attempts/mushroom/tick).
        """
        return self.random_tick_speed * self.spread_chance / self.blocks_per_section


DEFAULT_CONFIG = FarmConfig()


# =============================================================================
# 1. Planting Layouts
# =============================================================================
def _make_grid_with_shift(
    n_initial: int,
    spacing: int,
    origin_shift=(0, 0),
    center_extent: int | None = None,
    config: FarmConfig = DEFAULT_CONFIG,
):
    """Build a compact centred square-grid layout with an optional ``(dx, dz)`` shift.

    For non-square counts (e.g. ``n_initial = 24`` or ``31``), grid slots inside
    the ``side × side`` bounding square are filled from the centre outward using
    Chebyshev distance, then Manhattan distance, then ``(iz, ix)`` tie-breaking.

    Parameters
    ----------
    n_initial : int
        Number of mushrooms to place (must be ``>= 1``).
    spacing : int
        Centre-to-centre spacing between adjacent grid points in blocks (``>= 1``).
    origin_shift : tuple[int, int], optional
        Extra ``(dx, dz)`` offset applied after centring (used to stagger the
        brown grid relative to the red grid in dual-species layouts).
    center_extent : int | None, optional
        Combined bounding extent used to centre paired grids symmetrically inside
        the farm. If ``None``, defaults to ``(side - 1) * spacing``.
    config : FarmConfig, optional
        Farm dimensions.

    Returns
    -------
    tuple[tuple[int, int], ...]
        Ordered ``(x, z)`` integer coordinates guaranteed to lie inside the farm.

    Raises
    ------
    ValueError
        If ``n_initial < 1``, ``spacing < 1``, or any coordinate falls outside
        ``[0, config.width) × [0, config.depth)``.
    """
    n_initial, spacing = int(n_initial), int(spacing)
    if n_initial < 1 or spacing < 1:
        raise ValueError("n_initial and spacing must be positive integers")

    side = math.ceil(math.sqrt(n_initial))
    centre = (side - 1) / 2
    # Fill inner slots closest to the grid centre first so partial squares stay compact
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
    """Return a compact, centred single-species square-grid layout on the farm.

    Parameters
    ----------
    n_initial : int
        Number of starter mushrooms.
    spacing : int
        Grid spacing in blocks.
    config : FarmConfig, optional
        Farm dimensions.

    Returns
    -------
    tuple[tuple[int, int], ...]
        ``(x, z)`` coordinates of all starter mushrooms.
    """
    return _make_grid_with_shift(n_initial, spacing, config=config)


def make_dual_layout(n_red: int, n_brown: int, spacing: int, config: FarmConfig = DEFAULT_CONFIG):
    """Return a non-overlapping interleaved ``(red_coords, brown_coords)`` layout.

    When both species share the same bounding grid size (e.g. ``25R + 25B`` at
    ``spacing = 6``, or ``36R + 36B`` at ``spacing = 5``), the brown grid is
    shifted diagonally by ``(spacing // 2, spacing // 2)`` (a body-centred
    square lattice) and the combined bounding box is centred inside the farm.
    For asymmetric counts (e.g. ``36R + 25B`` at ``spacing = 6``), the two
    centred grids naturally interleave at midpoints without colliding.

    Parameters
    ----------
    n_red : int
        Number of starter red mushrooms.
    n_brown : int
        Number of starter brown mushrooms (``0`` falls back to single-species).
    spacing : int
        Same-species grid spacing in blocks (must be ``>= 2`` for symmetric dual grids).
    config : FarmConfig, optional
        Farm dimensions.

    Returns
    -------
    tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]
        Pair ``(red_coords, brown_coords)`` with zero overlapping cells.

    Raises
    ------
    ValueError
        If the interleaved layout exceeds the farm bounds or produces any overlap.
    """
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


# =============================================================================
# 2. Vanilla 4-Step 3D Random Walk on a Flat Farm
# =============================================================================
def propose_target(source, grid, rng, config: FarmConfig = DEFAULT_CONFIG):
    """Propose a landing cell using vanilla ``MushroomBlock.randomTick``'s 4-step walk.

    Each step draws ``dx, dz ∈ {-1, 0, +1}`` uniformly and
    ``dy = nextInt(2) - nextInt(2) ∈ {-1, 0, +1}`` (probabilities ``1/4, 1/2, 1/4``).
    On a flat farm, ``dy == -1`` hits solid ground and ``dy == +1`` lacks a
    supporting block underneath, so only ``dy == 0`` (50% of steps) can be valid.
    A candidate must also lie inside ``[0, width) × [0, depth)`` and be empty air
    (``grid[tx, tz] == 0``).

    Parameters
    ----------
    source : tuple[int, int]
        ``(x, z)`` position of the spreading parent mushroom.
    grid : np.ndarray
        2D integer occupancy grid of shape ``(width, depth)`` where ``0`` is air
        and non-zero values are occupied cells (red or brown mushrooms).
    rng : np.random.Generator
        NumPy random generator for reproducible draws.
    config : FarmConfig, optional
        Farm bounds and ``walk_steps`` count (default ``4``).

    Returns
    -------
    tuple[int, int] | None
        Valid empty ``(tx, tz)`` target cell, or ``None`` if the final candidate
        failed the vertical, boundary, or empty-air check.
    """
    cx, cz = source
    w, d = config.width, config.depth

    # Initial proposal before the 4-iteration walk loop (matches Java MushroomBlock.java)
    tx = cx + int(rng.integers(-1, 2))
    tz = cz + int(rng.integers(-1, 2))
    ty = int(rng.integers(0, 2)) - int(rng.integers(0, 2))
    for _ in range(config.walk_steps):
        if ty == 0 and 0 <= tx < w and 0 <= tz < d and grid[tx, tz] == 0:
            cx, cz = tx, tz  # Advance walk origin only when intermediate cell is valid
        tx = cx + int(rng.integers(-1, 2))
        tz = cz + int(rng.integers(-1, 2))
        ty = int(rng.integers(0, 2)) - int(rng.integers(0, 2))
    return (tx, tz) if (ty == 0 and 0 <= tx < w and 0 <= tz < d and grid[tx, tz] == 0) else None


# =============================================================================
# 3. Single-Species & Dual-Species Discrete-Event Simulators
# =============================================================================
def simulate_farm(
    n_initial: int,
    spacing: int,
    seed: int,
    config: FarmConfig = DEFAULT_CONFIG,
    record: bool = False,
    record_events: bool = False,
):
    """Run one single-species discrete-event (Gillespie) stochastic simulation.

    Instead of stepping through every empty game tick, waiting times between
    spread attempts are sampled from ``Exponential(1 / (N_eligible * lambda))``,
    where ``N_eligible`` is the number of mushrooms currently below the local
    ``9×9`` crowding cap. Incremental ``nearby`` counts make each step O(N).

    Parameters
    ----------
    n_initial : int
        Number of starter mushrooms.
    spacing : int
        Grid spacing in blocks.
    seed : int
        Random seed for deterministic reproducibility.
    config : FarmConfig, optional
        Farm size, horizon, tick speed, and crowding parameters.
    record : bool, optional
        If ``True``, record ``(tick, total_mushrooms)`` after every attempt.
    record_events : bool, optional
        If ``True``, record ``(dx, dz)`` displacement vectors for every successful spread.

    Returns
    -------
    dict
        Summary dictionary with keys ``n_initial``, ``spacing``, ``final_count``,
        ``new_mushrooms``, ``attempts``, ``successful_spreads``, ``trajectory``
        (``np.ndarray`` of shape ``(K, 2)``), and ``events`` (list of ``(dx, dz)``).
    """
    rng = np.random.default_rng(int(seed))
    w, d, r, cap = config.width, config.depth, config.density_radius, config.density_cap
    rate = config.spread_rate_per_tick

    grid = np.zeros((w, d), dtype=np.int8)      # 0 = air, 1 = mushroom
    nearby = np.zeros((w, d), dtype=np.int16)   # Incremental 9x9 count per cell
    occupied = []

    def add_mushroom(x, z):
        grid[x, z] = 1
        occupied.append((x, z))
        # Increment 9x9 neighbourhood counter around (x, z)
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
    """Run one dual-species (Red + Brown) discrete-event stochastic simulation.

    Models vanilla Minecraft's exact dual-species interaction:
    - Red and brown mushrooms maintain **independent** ``9×9`` crowding counters
      (``nearby_r`` and ``nearby_b``), each capped at ``< config.density_cap``.
    - Both species share the same physical occupancy grid (``0 = air``, ``1 = red``,
      ``2 = brown``), so a mushroom of one colour blocks random-walk steps and
      landings of the other colour as a non-air block.

    Parameters
    ----------
    n_red : int
        Number of starter red mushrooms.
    n_brown : int
        Number of starter brown mushrooms.
    spacing : int
        Same-species grid spacing in blocks.
    seed : int
        Random seed for deterministic reproducibility.
    config : FarmConfig, optional
        Farm size, horizon, tick speed, and crowding parameters.

    Returns
    -------
    dict
        Summary dictionary with ``n_red``, ``n_brown``, ``n_initial``, ``spacing``,
        ``final_red``, ``final_brown``, ``final_count``, and ``new_mushrooms``.
    """
    rng = np.random.default_rng(int(seed))
    w, d, r, cap = config.width, config.depth, config.density_radius, config.density_cap
    rate = config.spread_rate_per_tick

    grid = np.zeros((w, d), dtype=np.int8)       # 0 = air, 1 = red, 2 = brown
    nearby_r = np.zeros((w, d), dtype=np.int16)  # Independent 9x9 counter for red
    nearby_b = np.zeros((w, d), dtype=np.int16)  # Independent 9x9 counter for brown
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
        # Draw uniformly from the combined pool of eligible red and brown sources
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


# =============================================================================
# 4. Monte Carlo Design Evaluation
# =============================================================================
def evaluate_design(
    design,
    seeds,
    config: FarmConfig = DEFAULT_CONFIG,
    planting_cost: float = 0.5,
    risk_aversion: float = 0.05,
):
    """Evaluate a single-species ``(n_initial, spacing)`` design across Monte Carlo seeds.

    Computes the risk-adjusted objective:
        ``objective = mean(net_new) - planting_cost * n_initial - risk_aversion * sd(final)``

    Passing the same ``seeds`` across candidate designs (common random numbers)
    reduces comparison noise during optimisation; disjoint seeds should be used
    for final validation.

    Parameters
    ----------
    design : tuple[int, int]
        ``(n_initial, spacing)`` pair.
    seeds : Iterable[int]
        Sequence of integer random seeds.
    config : FarmConfig, optional
        Farm configuration.
    planting_cost : float, optional
        Cost charged per starter mushroom (default ``0.5``).
    risk_aversion : float, optional
        Penalty weight per standard deviation of final count (default ``0.05``).

    Returns
    -------
    dict
        Summary statistics including ``mean_final``, ``sd_final``, ``mean_net_new``,
        ``p10_final``, ``p90_final``, ``objective``, and raw ``final_counts``.
    """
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
    """Evaluate a dual-species ``(n_red, n_brown, spacing)`` design across seeds.

    Reports both the cost-adjusted objective ``objective_c05`` (using
    ``planting_cost``) and the pure max-harvest objective ``objective_c00``
    (``planting_cost = 0``), plus per-starter efficiency ``new_per_seed``.

    Parameters
    ----------
    n_red, n_brown, spacing : int
        Initial red count, initial brown count, and same-species grid spacing.
    seeds : Iterable[int]
        Sequence of integer random seeds.
    config : FarmConfig, optional
        Farm configuration.
    planting_cost : float, optional
        Cost charged per total starter mushroom (default ``0.5``).
    risk_aversion : float, optional
        Penalty per standard deviation of total final count (default ``0.05``).

    Returns
    -------
    dict
        Summary statistics and raw ``final_counts`` array.
    """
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


# =============================================================================
# 5. Gaussian-Process Bayesian Optimisation (scikit-learn + scipy)
# =============================================================================
def fit_gp(X_norm: np.ndarray, y: np.ndarray) -> GaussianProcessRegressor:
    """Fit a Matérn 5/2 Gaussian-process surrogate to normalised 2D design inputs.

    Uses fixed length scales ``[0.25, 0.30]`` on ``[0, 1]^2`` and observation
    noise ``alpha = 0.08`` (with ``normalize_y=True``) so the surrogate remains
    transparent, fast, and free of hyperparameter-optimisation instability on
    small evaluation budgets.

    Parameters
    ----------
    X_norm : np.ndarray
        Normalised design coordinates of shape ``(N, 2)`` in ``[0, 1]^2``.
    y : np.ndarray
        Observed objective values of shape ``(N,)``.

    Returns
    -------
    GaussianProcessRegressor
        Fitted scikit-learn GP model supporting ``.predict(X, return_std=True)``.
    """
    kernel = Matern(length_scale=[0.25, 0.30], nu=2.5)
    gp = GaussianProcessRegressor(kernel=kernel, alpha=0.08, optimizer=None, normalize_y=True)
    return gp.fit(X_norm, y)


def expected_improvement(mean: np.ndarray, std: np.ndarray, best: float, xi: float = 0.01) -> np.ndarray:
    """Compute the Expected Improvement (EI) acquisition score for maximisation.

    For each candidate with GP predictive distribution ``N(mean, std^2)``:
        ``EI = (mean - best - xi) * Phi(z) + std * phi(z)``,  ``z = (mean - best - xi) / std``

    Parameters
    ----------
    mean : np.ndarray
        GP predicted objective means.
    std : np.ndarray
        GP predicted standard deviations.
    best : float
        Highest objective value observed so far.
    xi : float, optional
        Small exploration margin (default ``0.01``).

    Returns
    -------
    np.ndarray
        Non-negative Expected Improvement score for each candidate.
    """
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
    """Run GP + Expected Improvement over a discrete 2D grid of candidate designs.

    Parameters
    ----------
    all_designs : np.ndarray
        Array of shape ``(M, 2)`` listing all feasible integer ``(x0, x1)`` designs.
    initial_designs : Iterable[tuple[int, int]]
        Space-filling starter designs evaluated at ``iteration = 0``.
    eval_fn : Callable[[tuple[int, int]], dict]
        Function that evaluates one ``(x0, x1)`` design and returns a metrics dict
        containing ``obj_key``.
    n_iterations : int
        Number of sequential BO iterations to run after ``initial_designs``.
    lower, upper : np.ndarray
        Length-2 arrays giving the min/max bounds for normalising ``(x0, x1)`` to ``[0, 1]^2``.
    obj_key : str, optional
        Key in ``eval_fn``'s return dictionary to maximise (default ``"objective"``).

    Returns
    -------
    tuple[list[dict], pd.DataFrame, set[tuple[int, int]]]
        - ``history``: list of evaluation dicts in order, each annotated with
          ``x0``, ``x1``, ``iteration``, and ``best_so_far``.
        - ``pred_table``: DataFrame of final GP ``gp_mean``, ``gp_std``, and
          ``expected_improvement`` across all ``all_designs``.
        - ``evaluated``: set of all ``(x0, x1)`` tuples evaluated.
    """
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


# =============================================================================
# 6. Empirical Server Data Loaders & Spatial Aggregation
# =============================================================================
def load_single_validation(validation_dir: Path):
    """Load and concatenate all RCON validation ``summary*.csv`` files for 24 and 31 mushrooms.

    Parameters
    ----------
    validation_dir : Path
        Path to ``Rcon_opti/validation_runs`` containing ``24 Mushrooms/`` and
        ``31 Mushrooms/`` subfolders.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        ``(emp_24, emp_31)`` DataFrames of completed 50,000-tick server replicates.
    """
    def _load(folder):
        return pd.concat([pd.read_csv(f) for f in sorted((validation_dir / folder).glob("summary*.csv"))], ignore_index=True)
    return _load("24 Mushrooms"), _load("31 Mushrooms")


def load_logger_events(logger_dir: Path):
    """Load all ``MushroomLogger`` spread-event CSVs for the 24- and 31-mushroom campaigns.

    Adds derived displacement columns:
    - ``dx``, ``dz``: signed target-minus-source block offsets.
    - ``dist``: Euclidean horizontal spread distance ``hypot(dx, dz)``.
    - ``cheb``: Chebyshev ring distance ``max(|dx|, |dz|)``.

    Parameters
    ----------
    logger_dir : Path
        Path to ``Server/plugins/MushroomLogger`` containing ``24 Mushroom Results/``
        and ``31 Mushroom Results/``.

    Returns
    -------
    pd.DataFrame
        Combined event table across all logged replicates.
    """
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
    """Aggregate ``(dx, dz)`` spread offsets into a ``9×9`` count and probability grid.

    Offsets outside ``[-4, +4]`` are ignored; index ``(4, 4)`` corresponds to the
    parent source cell ``(dx=0, dz=0)``.

    Parameters
    ----------
    dxs, dzs : Iterable[int]
        Sequences of horizontal ``dx`` and ``dz`` displacements.

    Returns
    -------
    tuple[np.ndarray, np.ndarray]
        ``(counts, probabilities)`` arrays of shape ``(9, 9)`` indexed as ``[dz+4, dx+4]``.
    """
    mat = np.zeros((9, 9), dtype=float)
    for dx, dz in zip(dxs, dzs):
        ix, iz = int(dx) + 4, int(dz) + 4
        if 0 <= ix < 9 and 0 <= iz < 9:
            mat[iz, ix] += 1.0
    total = mat.sum()
    return mat, (mat / total if total > 0 else mat)
