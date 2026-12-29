"""
_plot_utils.py — shared plot utilities for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""
import matplotlib.colors as mcolors
import numpy as np


def slice_grid(Rmax, dR):
    """
    Cell edges and cell centres of a square grid from -Rmax to Rmax.

    The grid has the whole number of cells that brings their width closest to
    dR, so the width differs from dR when dR does not divide 2 * Rmax.

    Returns
    -------
    edges, centers : numpy.ndarray
        n + 1 edges and n centres, in the units of Rmax.
    """
    if not (np.isfinite(Rmax) and Rmax > 0):
        raise ValueError(f"Rmax must be a positive number, got {Rmax}.")
    if not (np.isfinite(dR) and dR > 0):
        raise ValueError(f"dR must be a positive number, got {dR}.")
    n = max(1, int(round(2 * Rmax / dR)))
    edges = np.linspace(-Rmax, Rmax, n + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    return edges, centers


def require_cells_outside_earth(valid, Rmax, dR):
    """Raise ValueError if no cell of a slice grid has its centre outside the Earth."""
    if not np.any(valid):
        raise ValueError(
            f"No grid cell has its centre outside the Earth (r >= 1 R_E) for Rmax={Rmax} "
            f"and dR={dR}, so there is nothing to plot. Rmax must be greater than 1 R_E."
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
