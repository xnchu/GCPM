"""
plot_meridian.py — meridional/MLT slice visualization for GCPM package
Author: Xiangning Chu (chuxiangning_at_gmail.com)
"""

import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.axes_grid1 import make_axes_locatable

from ._plot_utils import color_norm, plot_earth, require_cells_outside_earth, slice_grid
from .gcpm_v24 import gcpm_v24

_SPECIES = [
    ('ne',  r'$n_e$ (cm$^{-3}$)',    0),
    ('nH',  r'$n_{H^+}$ (cm$^{-3}$)', 1),
    ('nHe', r'$n_{He^+}$ (cm$^{-3}$)', 2),
    ('nO',  r'$n_{O^+}$ (cm$^{-3}$)', 3),
]


def plot_meridian_slice(mlt, time, kp=1.0, Rmax=8.0, dR=0.1, zlog=True, cmap="jet", verbose=False,
                        workers=1):
    """
    Plot GCPM v2.4 plasma densities in a meridional plane at fixed MLT.

    Parameters
    ----------
    mlt : float
        Magnetic local time (hours) of the meridional plane (0-24).
    time : numpy.datetime64, datetime.datetime, or str
        UTC date and time. Strings are parsed as ISO-8601.
    kp : float, optional
        Planetary Kp index (default 1.0).
    Rmax : float, optional
        Half the width of the square plot in R_E (default 8.0). At least one
        grid cell must have its centre outside the Earth (r >= 1 R_E). The
        corner cells are the farthest out, so this needs Rmax greater than
        1/sqrt(2) (about 0.71) and a dR that is small enough.
    dR : float, optional
        Grid spacing in R_E (default 0.1). The grid has a whole number of
        cells from -Rmax to Rmax, so if dR does not divide 2 * Rmax the
        spacing is the possible one closest to dR.
    zlog : bool, optional
        Use logarithmic color scale (default True).
    cmap : str, optional
        Matplotlib colormap name (default 'jet').
    verbose : bool, optional
        Print model calculation progress (default False).
    workers : int, optional
        Number of processes among which the grid cells are divided (default 1),
        as for gcpm_v24. The densities are the same as with workers=1.

    Returns
    -------
    fig : matplotlib.figure.Figure
        Figure with 2x2 panel layout (ne, nH, nHe, nO).

    Raises
    ------
    ValueError
        If Rmax or dR is not positive, or if no grid cell has its
        centre outside the Earth.
    """
    edges, centers = slice_grid(Rmax, dR)

    rhoc, zc = np.meshgrid(centers, centers)
    rhoe, ze = np.meshgrid(edges,   edges)

    # Convert MLT to azimuthal angle: MLT=12 -> noon (sun direction, +x_SM)
    phi = (mlt - 12.0) * np.pi / 12.0
    xc = rhoc * np.cos(phi)
    yc = rhoc * np.sin(phi)

    # Mask out points inside the Earth (r < 1 R_E) to avoid warnings
    r = np.sqrt(xc**2 + yc**2 + zc**2)
    valid = r >= 1.0
    require_cells_outside_earth(valid, Rmax, dR)

    ne  = np.full(xc.shape, np.nan, dtype='float32')
    nH  = np.full(xc.shape, np.nan, dtype='float32')
    nHe = np.full(xc.shape, np.nan, dtype='float32')
    nO  = np.full(xc.shape, np.nan, dtype='float32')

    ne[valid], nH[valid], nHe[valid], nO[valid] = gcpm_v24(
        xc[valid], yc[valid], zc[valid],
        time, kp=kp, verbose=verbose, workers=workers,
    )

    results = [ne, nH, nHe, nO]

    mlt_opp = (mlt + 12.0) % 24.0
    left_label  = f'{mlt_opp:4.1f} MLT'
    right_label = f'{mlt:4.1f} MLT'

    fig, axes = plt.subplots(2, 2, figsize=(10, 9))
    axes = axes.flatten()

    for ax, (label, zlabel, idx) in zip(axes, _SPECIES):
        data = results[idx]
        norm = color_norm(data, zlog)

        sm = ax.pcolormesh(rhoe, ze, data, cmap=cmap, norm=norm, shading='flat')
        plot_earth(ax)

        ax.set_xlim(-Rmax, Rmax)
        ax.set_ylim(-Rmax, Rmax)
        ax.set_aspect('equal')
        ax.set_xlabel(r'$\rho_{SM}$ ($R_E$)')
        ax.set_ylabel(r'$z_{SM}$ ($R_E$)')
        ax.set_title(label)
        ax.text(-Rmax * 0.9, 0, left_label,  va='center', fontsize=8)
        ax.text( Rmax * 0.6, 0, right_label, va='center', fontsize=8)

        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="5%", pad=0.05)
        fig.colorbar(sm, cax=cax, label=zlabel)

    fig.suptitle(
        f'GCPM v2.4 Meridional Slice  |  MLT {mlt:.1f}h  '
        f'{time}  Kp {kp}',
        fontsize=12)
    fig.tight_layout()
    return fig
