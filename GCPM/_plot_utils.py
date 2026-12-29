"""
_plot_utils.py — shared plot utilities for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import matplotlib.colors as mcolors
import numpy as np


def slice_grid(Rmax, dR):
    """
    Cell edges and cell centres of a square grid from -Rmax to Rmax.

    The grid has the whole number of cells (at least one) that brings their
    width closest to dR, so the width differs from dR when dR does not divide
    2 * Rmax. If two numbers are equally close, the grid has the larger one.

    Returns
    -------
    edges, centers : numpy.ndarray
        n + 1 edges and n centres, in the units of Rmax.
    """
    if not (np.isfinite(Rmax) and Rmax > 0):
        raise ValueError(f"Rmax must be a positive number, got {Rmax}.")
    if not (np.isfinite(dR) and dR > 0):
        raise ValueError(f"dR must be a positive number, got {dR}.")
    # Not round(2 * Rmax / dR): the width goes as 1 / n, so the closest number of
    # cells is not always the closest width (2 cells, not 1, for a ratio of 1.43).
    n = max(1, int(np.floor(2 * Rmax / dR)))
    if abs(2 * Rmax / (n + 1) - dR) <= abs(2 * Rmax / n - dR):
        n += 1
    edges = np.linspace(-Rmax, Rmax, n + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    return edges, centers


def require_cells_outside_earth(valid, Rmax, dR):
    """
    Raise ValueError if no cell of a slice grid has its centre outside the Earth.

    The centres farthest out are those of the corner cells. They approach
    sqrt(2) * Rmax as dR decreases, so a fine enough grid has cells outside the
    Earth if Rmax is greater than 1 / sqrt(2), and none has them otherwise.
    """
    if not np.any(valid):
        if np.sqrt(2) * Rmax > 1:
            advice = "The cells are too coarse for this Rmax: use a smaller dR or a larger Rmax."
        else:
            advice = ("Rmax must be greater than 1/sqrt(2) (about 0.71) R_E, so that the corners of "
                      "the grid are outside the Earth; a smaller dR alone does not help.")
        raise ValueError(
            f"No grid cell has its centre outside the Earth (r >= 1 R_E) for Rmax={Rmax} "
            f"and dR={dR}, so there is nothing to plot. {advice}"
        )


def color_norm(data, zlog):
    """
    Colour normalisation that spans the finite values of data.

    With zlog only the positive values count. If there are no such values
    (all cells masked, or a density that is zero everywhere), the limits are
    arbitrary but valid, so that the panel is drawn empty instead of failing.
    """
    values = data[np.isfinite(data)]
    if zlog:
        values = values[values > 0]
        if values.size == 0:
            return mcolors.LogNorm(vmin=1e-3, vmax=1.0)
        return mcolors.LogNorm(vmin=float(values.min()), vmax=float(values.max()))
    if values.size == 0:
        return mcolors.Normalize(vmin=0.0, vmax=1.0)
    return mcolors.Normalize(vmin=float(values.min()), vmax=float(values.max()))


def plot_earth(ax):
    """Draw the Earth as a filled disk of radius 1 at the origin."""
    theta = np.linspace(0, 2 * np.pi, 360)
    ax.fill(np.cos(theta), np.sin(theta), color='lightgray', zorder=5)
    ax.plot(np.cos(theta), np.sin(theta), 'k-', lw=0.8, zorder=6)
