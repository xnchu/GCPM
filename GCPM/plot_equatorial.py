"""
plot_equatorial.py — equatorial slice visualization for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.axes_grid1 import make_axes_locatable

from ._plot_utils import plot_earth_xy
from .gcpm_v24 import gcpm_v24

_SPECIES = [
    ('ne',  r'$n_e$ (cm$^{-3}$)',   0),
    ('nH',  r'$n_{H^+}$ (cm$^{-3}$)', 1),
    ('nHe', r'$n_{He^+}$ (cm$^{-3}$)', 2),
    ('nO',  r'$n_{O^+}$ (cm$^{-3}$)', 3),
]


def plot_equator_slice(time, kp=1.0, Rmax=10.0, dR=0.5, zlog=True, cmap="jet", verbose=False):
    """
    Plot GCPM v2.4 plasma densities in the equatorial (SM x-y) plane.

    Parameters
    ----------
    time : numpy.datetime64, datetime.datetime, or str
        UTC date and time. Strings are parsed as ISO-8601.
    kp : float, optional
        Planetary Kp index (default 1.0).
    Rmax : float, optional
        Radial extent of plot in R_E (default 10.0).
    dR : float, optional
        Grid spacing in R_E (default 0.5).
    zlog : bool, optional
        Use logarithmic color scale (default True).
    cmap : str, optional
        Matplotlib colormap name (default 'jet').
    verbose : bool, optional
        Print model calculation progress (default False).

    Returns
    -------
    fig : matplotlib.figure.Figure
        Figure with 2x2 panel layout (ne, nH, nHe, nO).
    """
    nR = int(2 * Rmax / dR)
    edges = np.linspace(-Rmax, Rmax, nR + 1)
    centers = edges[:-1] + 0.5 * dR
    xc, yc = np.meshgrid(centers, centers)
    zc = np.zeros_like(xc)

    # Mask out points inside the Earth (r < 1 R_E) to avoid warnings
    r = np.sqrt(xc**2 + yc**2)
    valid = r.ravel() >= 1.0
    shape = xc.shape
    n = xc.size

    ne  = np.full(n, np.nan, dtype='float32')
    nH  = np.full(n, np.nan, dtype='float32')
    nHe = np.full(n, np.nan, dtype='float32')
    nO  = np.full(n, np.nan, dtype='float32')

    if valid.any():
        ne[valid], nH[valid], nHe[valid], nO[valid] = gcpm_v24(
            xc.ravel()[valid], yc.ravel()[valid], zc.ravel()[valid],
            time, kp=kp, verbose=verbose,
        )

    results = [ne.reshape(shape), nH.reshape(shape),
               nHe.reshape(shape), nO.reshape(shape)]

    xe, ye = np.meshgrid(edges, edges)

    fig, axes = plt.subplots(2, 2, figsize=(10, 9))
    axes = axes.flatten()

    for ax, (label, zlabel, idx) in zip(axes, _SPECIES):
        data = results[idx]
        if zlog:
            pos = data[data > 0]
            vmin = float(np.nanmin(pos)) if pos.size > 0 else 1e-3
            vmax = float(np.nanmax(data))
            norm = mcolors.LogNorm(vmin=vmin, vmax=vmax)
        else:
            norm = mcolors.Normalize(vmin=float(np.nanmin(data)),
                                     vmax=float(np.nanmax(data)))

        sm = ax.pcolormesh(ye, xe, data, cmap=cmap, norm=norm, shading='flat')
        plot_earth_xy(ax)

        ax.set_xlim(Rmax, -Rmax)
        ax.set_ylim(-Rmax, Rmax)
        ax.set_aspect('equal')
        ax.set_xlabel(r'$y_{SM}$ ($R_E$)')
        ax.set_ylabel(r'$x_{SM}$ ($R_E$)')
        ax.set_title(label)

        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="5%", pad=0.05)
        fig.colorbar(sm, cax=cax, label=zlabel)

    fig.suptitle(f'GCPM v2.4 Equatorial Slice  |  {time}  Kp {kp}',
                 fontsize=12)
    fig.tight_layout()
    return fig
