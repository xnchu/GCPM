"""
tutorial.py — Comprehensive Tutorial for the GCPM Python Package
Author: Xiangning Chu (chuxiangning_at_gmail.com)

Global Core Plasma Model (GCPM) v2.4 with IRI-2026
===================================================

This tutorial demonstrates every feature of the GCPM Python wrapper.
GCPM provides electron and ion number densities (e-, H+, He+, O+) in
the plasmasphere and inner magnetosphere.

The model uses Solar Magnetic (SM) coordinates, where:
    - x_SM points toward the Sun
    - z_SM is along the Earth's magnetic dipole axis
    - y_SM completes the right-hand system (duskward)

Units:
    - Positions: Earth radii (R_E = 6371.2 km)
    - Densities: cm^-3
    - Time: numpy.datetime64, datetime.datetime, or ISO-8601 string (UTC)
    - Kp index: 0 to 9

Requirements:
    - The date must be from 1958-01-01 to 2028-11-30, the range of the
      IRI-2026 solar index file shipped with the package
    - Kp must be in [0, 9]

Run this tutorial:
    python examples/tutorial.py
"""

import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

from GCPM import gcpm_v24
from GCPM import plot_equator_slice, plot_meridian_slice

# All figures are saved into examples/figures/
_FIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(_FIG_DIR, exist_ok=True)


def _fig_path(name):
    """Return the full path for a figure file."""
    return os.path.join(_FIG_DIR, name)


# ============================================================================
# 1. SINGLE-POINT QUERY
# ============================================================================
# The simplest call: compute densities at one location in SM Cartesian coords.

print("=" * 70)
print("1. Single-Point Query (SM Cartesian)")
print("=" * 70)

# Position: 4 R_E along the x-axis (noon equatorial plasmasphere)
# Date: 2015-03-17 (St. Patrick's Day storm), 12 UT, quiet Kp=1
ne, nH, nHe, nO = gcpm_v24(
    x=4.0, y=0.0, z=0.0,
    time='2015-03-17T12:00', kp=1.0,
)

print(f"  Position: x=4.0, y=0.0, z=0.0 R_E (noon equator, 4 R_E)")
print(f"  Time: 2015-03-17T12:00 UTC, Kp=1.0")
print(f"  ne  = {ne[0]:.2f} cm^-3  (electron density)")
print(f"  nH+ = {nH[0]:.2f} cm^-3  (hydrogen ion)")
print(f"  nHe+= {nHe[0]:.2f} cm^-3  (helium ion)")
print(f"  nO+ = {nO[0]:.2f} cm^-3  (oxygen ion)")
print()


# ============================================================================
# 2. RADIAL PROFILE (Vectorized Call)
# ============================================================================
# GCPM accepts arrays for batch computation. Here we compute densities along
# a radial line from 1.5 to 8 R_E in the equatorial noon sector.

print("=" * 70)
print("2. Radial Density Profile (Noon Equator)")
print("=" * 70)

r_values = np.linspace(1.5, 8.0, 326)  # every 0.02 R_E
x = r_values.copy()
y = np.zeros_like(x)
z = np.zeros_like(x)

ne, nH, nHe, nO = gcpm_v24(x, y, z, time='2015-03-17T12:00', kp=2.0)

print(f"  {'R (RE)':>8}  {'ne':>12}  {'nH+':>12}  {'nHe+':>12}  {'nO+':>12}")
print("  " + "-" * 62)
for i in range(0, len(r_values), 25):  # print every 0.5 R_E
    print(f"  {r_values[i]:8.1f}  {ne[i]:12.2f}  {nH[i]:12.2f}  {nHe[i]:12.2f}  {nO[i]:12.2f}")
print()

# Plot the radial profile
fig, ax = plt.subplots(figsize=(8, 5))
ax.semilogy(r_values, ne,  'k-',  lw=2, label=r'$n_e$')
ax.semilogy(r_values, nH,  'r-',  lw=2, label=r'$n_{H^+}$')
ax.semilogy(r_values, nHe, 'b-',  lw=2, label=r'$n_{He^+}$')
ax.semilogy(r_values, nO,  'g-',  lw=2, label=r'$n_{O^+}$')
ax.set_xlabel('Radial Distance ($R_E$)', fontsize=12)
ax.set_ylabel('Number Density (cm$^{-3}$)', fontsize=12)
ax.set_title('GCPM v2.4 Radial Profile — Noon Equator\n'
             'Date: 2015-03-17, UT=12h, Kp=2', fontsize=12)
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)
ax.set_xlim(1.5, 8.0)
fig.tight_layout()
fig.savefig(_fig_path("tutorial_radial_profile.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_radial_profile.png')}")
print()


# ============================================================================
# 3. NATIVE DIPOLE COORDINATES
# ============================================================================
# Alternative interface using native dipole coordinates:
#   r     — radial distance (R_E)
#   amlt  — Magnetic Local Time (hours, 0-24; 12 = noon)
#   alatr — SM latitude (radians; 0 = equator)

print("=" * 70)
print("3. Native Dipole Coordinates Interface")
print("=" * 70)

# Same point as Section 1, but in native coords: r=4, MLT=12 (noon), lat=0
ne_n, nH_n, nHe_n, nO_n = gcpm_v24.native(
    r=4.0, amlt=12.0, alatr=0.0,
    time='2015-03-17T12:00', kp=1.0,
)

print(f"  Position: r=4.0 R_E, MLT=12h (noon), lat=0 rad (equator)")
print(f"  ne  = {ne_n[0]:.2f} cm^-3")
print(f"  nH+ = {nH_n[0]:.2f} cm^-3")
print()

# MLT scan at fixed r=3.5 R_E in the equatorial plane
mlt_values = np.linspace(0.0, 24.0, 481)  # 0 to 24 MLT
r_arr   = np.full_like(mlt_values, 3.5)
lat_arr = np.zeros_like(mlt_values)

ne_mlt, nH_mlt, nHe_mlt, nO_mlt = gcpm_v24.native(
    r_arr, mlt_values, lat_arr,
    time='2015-03-17T12:00', kp=2.0,
)

fig, ax = plt.subplots(figsize=(8, 5))
ax.semilogy(mlt_values, ne_mlt,  'k-',  lw=2, label=r'$n_e$')
ax.semilogy(mlt_values, nH_mlt,  'r--', lw=2, label=r'$n_{H^+}$')
ax.semilogy(mlt_values, nHe_mlt, 'b-.', lw=2, label=r'$n_{He^+}$')
ax.semilogy(mlt_values, nO_mlt,  'g:',  lw=2, label=r'$n_{O^+}$')
ax.set_xlabel('Magnetic Local Time (hours)', fontsize=12)
ax.set_ylabel('Number Density (cm$^{-3}$)', fontsize=12)
ax.set_title('GCPM v2.4 MLT Profile at r=3.5 $R_E$ (Equator)\n'
             'Date: 2015-03-17, UT=12h, Kp=2', fontsize=12)
ax.set_xlim(0, 24)
ax.set_xticks(np.arange(0, 25, 3))
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)
ax.axvline(12, color='orange', ls='--', alpha=0.5, label='Noon')
fig.tight_layout()
fig.savefig(_fig_path("tutorial_mlt_profile.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_mlt_profile.png')}")
print()


# ============================================================================
# 4. Kp DEPENDENCE — Storm vs Quiet
# ============================================================================
# GCPM models the plasmasphere erosion during geomagnetic storms.
# Higher Kp shrinks the plasmapause and reduces densities at large L-shells.

print("=" * 70)
print("4. Kp Dependence — Storm vs Quiet Plasmasphere")
print("=" * 70)

r_fine = np.linspace(2.0, 8.0, 301)
x_fine = r_fine.copy()
y_fine = np.zeros_like(x_fine)
z_fine = np.zeros_like(x_fine)

kp_list = [1.0, 3.0, 5.0, 7.0]
colors  = ['blue', 'green', 'orange', 'red']

fig, ax = plt.subplots(figsize=(8, 5))

for kp_val, clr in zip(kp_list, colors):
    ne_kp, _, _, _ = gcpm_v24(x_fine, y_fine, z_fine,
                               time='2015-03-17T12:00', kp=kp_val)
    ax.semilogy(r_fine, ne_kp, color=clr, lw=2, label=f'Kp = {kp_val:.0f}')
    print(f"  Kp={kp_val:.0f}: ne at 4 R_E = {ne_kp[np.argmin(np.abs(r_fine - 4.0))]:.1f} cm^-3")

ax.set_xlabel('Radial Distance ($R_E$)', fontsize=12)
ax.set_ylabel('Electron Density (cm$^{-3}$)', fontsize=12)
ax.set_title('GCPM v2.4 — Plasmasphere Erosion with Kp\n'
             'Noon Equator, 2015-03-17 12 UT', fontsize=12)
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)
ax.set_xlim(2.0, 8.0)
fig.tight_layout()
fig.savefig(_fig_path("tutorial_kp_dependence.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_kp_dependence.png')}")
print()


# ============================================================================
# 5. LATITUDE PROFILE — Density at Constant Radial Distance
# ============================================================================
# Compute density at fixed r and MLT, varying SM latitude from -60 to +60
# degrees. Note: this traces a constant-r arc, not a magnetic field line.

print("=" * 70)
print("5. Latitude Profile — Density at Constant Radial Distance")
print("=" * 70)

lat_deg = np.linspace(-60, 60, 481)
lat_rad = np.deg2rad(lat_deg)
r_lat   = np.full_like(lat_rad, 3.0)
mlt_lat = np.full_like(lat_rad, 12.0)

ne_lat, nH_lat, nHe_lat, nO_lat = gcpm_v24.native(
    r_lat, mlt_lat, lat_rad,
    time='2015-03-17T12:00', kp=2.0,
)

fig, ax = plt.subplots(figsize=(8, 5))
ax.semilogy(lat_deg, ne_lat,  'k-',  lw=2, label=r'$n_e$')
ax.semilogy(lat_deg, nH_lat,  'r--', lw=2, label=r'$n_{H^+}$')
ax.semilogy(lat_deg, nHe_lat, 'b-.', lw=2, label=r'$n_{He^+}$')
ax.semilogy(lat_deg, nO_lat,  'g:',  lw=2, label=r'$n_{O^+}$')
ax.set_xlabel('SM Latitude (degrees)', fontsize=12)
ax.set_ylabel('Number Density (cm$^{-3}$)', fontsize=12)
ax.set_title('GCPM v2.4 Latitude Profile at Constant r=3 $R_E$, MLT=12h\n'
             'Date: 2015-03-17, UT=12h, Kp=2', fontsize=12)
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)
ax.set_xlim(-60, 60)
fig.tight_layout()
fig.savefig(_fig_path("tutorial_latitude_profile.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_latitude_profile.png')}")
print()


# ============================================================================
# 6. LATITUDE PROFILE — Field-Aligned Density at Constant L-Shell
# ============================================================================
# Compute density along a dipole field line at constant L=3.0.
# For a dipole, the radial distance varies with latitude as:
#     r = L * cos^2(lambda)
# where lambda is the SM latitude. This traces the actual field line,
# unlike Section 5 which held r fixed.

print("=" * 70)
print("6. Latitude Profile — Field-Aligned Density at Constant L-Shell")
print("=" * 70)

L_shell = 3.0
lat_fa_deg = np.linspace(-60, 60, 481)
lat_fa_rad = np.deg2rad(lat_fa_deg)
r_fa = L_shell * np.cos(lat_fa_rad) ** 2   # dipole: r = L cos^2(lambda)
mlt_fa = np.full_like(lat_fa_rad, 12.0)

# Skip points that fall inside the Earth (r < 1 R_E)
outside = r_fa >= 1.0
ne_fa  = np.full_like(lat_fa_rad, np.nan)
nH_fa  = np.full_like(lat_fa_rad, np.nan)
nHe_fa = np.full_like(lat_fa_rad, np.nan)
nO_fa  = np.full_like(lat_fa_rad, np.nan)

ne_fa[outside], nH_fa[outside], nHe_fa[outside], nO_fa[outside] = gcpm_v24.native(
    r_fa[outside], mlt_fa[outside], lat_fa_rad[outside],
    time='2015-03-17T12:00', kp=2.0,
)

fig, ax = plt.subplots(figsize=(8, 5))
ax.semilogy(lat_fa_deg, ne_fa,  'k-',  lw=2, label=r'$n_e$')
ax.semilogy(lat_fa_deg, nH_fa,  'r--', lw=2, label=r'$n_{H^+}$')
ax.semilogy(lat_fa_deg, nHe_fa, 'b-.', lw=2, label=r'$n_{He^+}$')
ax.semilogy(lat_fa_deg, nO_fa,  'g:',  lw=2, label=r'$n_{O^+}$')
ax.set_xlabel('SM Latitude (degrees)', fontsize=12)
ax.set_ylabel('Number Density (cm$^{-3}$)', fontsize=12)
ax.set_title('GCPM v2.4 Field-Aligned Profile at L=3, MLT=12h\n'
             'Date: 2015-03-17, UT=12h, Kp=2', fontsize=12)
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)
ax.set_xlim(-60, 60)
fig.tight_layout()
fig.savefig(_fig_path("tutorial_field_aligned.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_field_aligned.png')}")
print()


# ============================================================================
# 7. EQUATORIAL SLICE PLOT (Built-in)
# ============================================================================
# The package provides a built-in equatorial slice plotter that creates a
# 2x2 panel plot of ne, H+, He+, O+ in the SM x-y plane.

print("=" * 70)
print("7. Equatorial Slice Plot (Built-in)")
print("=" * 70)

fig_eq = plot_equator_slice(
    time='2015-03-17T12:00',
    kp=2.0,
    Rmax=8.0,      # plot extent in R_E
    dR=0.05,       # grid spacing in R_E (time goes as 1/dR^2)
    zlog=True,     # logarithmic color scale
    cmap="jet",    # colormap
)
fig_eq.savefig(_fig_path("tutorial_equatorial_slice.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_equatorial_slice.png')}")
print()


# ============================================================================
# 8. MERIDIONAL SLICE PLOT (Built-in)
# ============================================================================
# The built-in meridional plotter shows density in a plane at fixed MLT.
# MLT=12 gives the noon-midnight meridian.

print("=" * 70)
print("8. Meridional Slice Plot (Built-in, Noon-Midnight)")
print("=" * 70)

fig_mer = plot_meridian_slice(
    mlt=12.0,       # noon-midnight meridian
    time='2015-03-17T12:00',
    kp=2.0,
    Rmax=6.0,
    dR=0.05,
    zlog=True,
    cmap="jet",
)
fig_mer.savefig(_fig_path("tutorial_meridional_slice.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_meridional_slice.png')}")
print()


# ============================================================================
# 9. CUSTOM 2D PLOT — Equatorial Electron Density (Single Panel)
# ============================================================================
# This demonstrates how to build your own 2D visualization using the raw
# gcpm_v24() output, without using the built-in plotting functions.

print("=" * 70)
print("9. Custom 2D Plot — Equatorial Electron Density")
print("=" * 70)

Rmax = 8.0
dR = 0.05
edges = np.linspace(-Rmax, Rmax, int(2 * Rmax / dR) + 1)
centers = 0.5 * (edges[:-1] + edges[1:])
xg, yg = np.meshgrid(centers, centers)
zg = np.zeros_like(xg)

# Only compute points outside the Earth (r >= 1 R_E)
r_grid = np.sqrt(xg**2 + yg**2)
valid = r_grid.ravel() >= 1.0
ne_2d = np.full(xg.size, np.nan, dtype='float32')
ne_2d[valid], _, _, _ = gcpm_v24(
    xg.ravel()[valid], yg.ravel()[valid], zg.ravel()[valid],
    time='2015-03-17T12:00', kp=2.0,
)
ne_2d = ne_2d.reshape(xg.shape)

fig, ax = plt.subplots(figsize=(7, 6))

# Use edge arrays for pcolormesh
xe, ye = np.meshgrid(edges, edges)
pcm = ax.pcolormesh(
    ye, xe, ne_2d,
    cmap="viridis",
    norm=mcolors.LogNorm(vmin=1, vmax=1e4),
    shading="flat",
)

# Draw Earth
theta = np.linspace(0, 2 * np.pi, 360)
ax.fill(np.cos(theta), np.sin(theta), color="lightgray", zorder=5)
ax.plot(np.cos(theta), np.sin(theta), "k-", lw=0.8, zorder=6)

# Sun direction label
ax.annotate("Sun", xy=(0, Rmax * 0.9), fontsize=10, ha="center", va="center",
            color="orange", fontweight="bold")

ax.set_xlim(Rmax, -Rmax)   # y_SM axis (dusk on left)
ax.set_ylim(-Rmax, Rmax)   # x_SM axis (sun on top)
ax.set_xlabel(r"$y_{SM}$ ($R_E$)", fontsize=12)
ax.set_ylabel(r"$x_{SM}$ ($R_E$)", fontsize=12)
ax.set_aspect("equal")
ax.set_title("Equatorial Electron Density — GCPM v2.4\n"
             "2015-03-17, UT=12h, Kp=2", fontsize=12)

cbar = fig.colorbar(pcm, ax=ax, label=r"$n_e$ (cm$^{-3}$)", shrink=0.8)
fig.tight_layout()
fig.savefig(_fig_path("tutorial_custom_equatorial.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_custom_equatorial.png')}")
print()


# ============================================================================
# 10. DAWN-DUSK ASYMMETRY
# ============================================================================
# The plasmasphere has a bulge in the dusk sector. Compare dawn (MLT=6)
# and dusk (MLT=18) radial profiles to see this asymmetry.

print("=" * 70)
print("10. Dawn-Dusk Asymmetry")
print("=" * 70)

r_asym = np.linspace(2.0, 8.0, 301)
lat_zero = np.zeros_like(r_asym)

# Dawn: MLT = 6
ne_dawn, _, _, _ = gcpm_v24.native(
    r_asym, np.full_like(r_asym, 6.0), lat_zero,
    time='2015-03-17T12:00', kp=2.0,
)

# Dusk: MLT = 18
ne_dusk, _, _, _ = gcpm_v24.native(
    r_asym, np.full_like(r_asym, 18.0), lat_zero,
    time='2015-03-17T12:00', kp=2.0,
)

# Noon: MLT = 12
ne_noon, _, _, _ = gcpm_v24.native(
    r_asym, np.full_like(r_asym, 12.0), lat_zero,
    time='2015-03-17T12:00', kp=2.0,
)

fig, ax = plt.subplots(figsize=(8, 5))
ax.semilogy(r_asym, ne_dawn, 'b-',  lw=2, label='Dawn (MLT=6)')
ax.semilogy(r_asym, ne_noon, 'k--', lw=2, label='Noon (MLT=12)')
ax.semilogy(r_asym, ne_dusk, 'r-',  lw=2, label='Dusk (MLT=18)')
ax.set_xlabel('Radial Distance ($R_E$)', fontsize=12)
ax.set_ylabel('Electron Density (cm$^{-3}$)', fontsize=12)
ax.set_title('GCPM v2.4 — Dawn-Dusk Asymmetry (Plasmasphere Bulge)\n'
             '2015-03-17, UT=12h, Kp=2', fontsize=12)
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)
ax.set_xlim(2.0, 8.0)
fig.tight_layout()
fig.savefig(_fig_path("tutorial_dawn_dusk.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_dawn_dusk.png')}")
print()


# ============================================================================
# 11. COMPOSITION RATIO — Ion Fractions vs Radial Distance
# ============================================================================
# Show how the dominant ion species transitions from O+ (near Earth)
# to H+ (outer plasmasphere) as radial distance increases.

print("=" * 70)
print("11. Ion Composition Fractions vs Radial Distance")
print("=" * 70)

r_comp = np.linspace(1.5, 7.0, 276)
x_comp = r_comp.copy()
y_comp = np.zeros_like(x_comp)
z_comp = np.zeros_like(x_comp)

ne_c, nH_c, nHe_c, nO_c = gcpm_v24(
    x_comp, y_comp, z_comp,
    time='2015-03-17T12:00', kp=2.0,
)

# Compute ion fractions (each ion / total ion density)
n_total = nH_c + nHe_c + nO_c
frac_H  = nH_c  / n_total * 100
frac_He = nHe_c / n_total * 100
frac_O  = nO_c  / n_total * 100

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

# Left: absolute densities
ax1.semilogy(r_comp, ne_c,   'k-',  lw=2, label=r'$n_e$')
ax1.semilogy(r_comp, nH_c,   'r-',  lw=2, label=r'$n_{H^+}$')
ax1.semilogy(r_comp, nHe_c,  'b-',  lw=2, label=r'$n_{He^+}$')
ax1.semilogy(r_comp, nO_c,   'g-',  lw=2, label=r'$n_{O^+}$')
ax1.set_xlabel('Radial Distance ($R_E$)', fontsize=12)
ax1.set_ylabel('Number Density (cm$^{-3}$)', fontsize=12)
ax1.set_title('Absolute Densities', fontsize=12)
ax1.legend(fontsize=10)
ax1.grid(True, alpha=0.3)
ax1.set_xlim(1.5, 7.0)

# Right: ion fractions
ax2.plot(r_comp, frac_H,  'r-',  lw=2, label=r'$H^+$ %')
ax2.plot(r_comp, frac_He, 'b-',  lw=2, label=r'$He^+$ %')
ax2.plot(r_comp, frac_O,  'g-',  lw=2, label=r'$O^+$ %')
ax2.set_xlabel('Radial Distance ($R_E$)', fontsize=12)
ax2.set_ylabel('Ion Fraction (%)', fontsize=12)
ax2.set_title('Ion Composition', fontsize=12)
ax2.legend(fontsize=10)
ax2.grid(True, alpha=0.3)
ax2.set_xlim(1.5, 7.0)
ax2.set_ylim(0, 105)

fig.suptitle('GCPM v2.4 — Ion Composition Along Noon Equator\n'
             '2015-03-17, UT=12h, Kp=2', fontsize=12, y=1.02)
fig.tight_layout()
fig.savefig(_fig_path("tutorial_ion_composition.png"), dpi=150, bbox_inches="tight")
print(f"  Saved: {_fig_path('tutorial_ion_composition.png')}")
print()


# ============================================================================
# SUMMARY
# ============================================================================
print("=" * 70)
print("Tutorial Complete!")
print("=" * 70)
print()
print("Functions demonstrated:")
print("  gcpm_v24(x, y, z, time, kp)              — SM Cartesian interface")
print("  gcpm_v24.native(r, amlt, alatr, time, kp) — Native dipole interface")
print("  plot_equator_slice(time, kp, ...)         — Built-in equatorial plot")
print("  plot_meridian_slice(mlt, time, kp, ...)   — Built-in meridional plot")
print()
print(f"Saved figures in: {_FIG_DIR}/")
print("  tutorial_radial_profile.png     — Radial density profile (Section 2)")
print("  tutorial_mlt_profile.png        — MLT scan at fixed r (Section 3)")
print("  tutorial_kp_dependence.png      — Kp storm effect (Section 4)")
print("  tutorial_latitude_profile.png   — Latitude profile at constant r (Section 5)")
print("  tutorial_field_aligned.png      — Field-aligned profile at L=3 (Section 6)")
print("  tutorial_equatorial_slice.png   — Equatorial 2x2 panel (Section 7)")
print("  tutorial_meridional_slice.png   — Meridional 2x2 panel (Section 8)")
print("  tutorial_custom_equatorial.png  — Custom single-panel plot (Section 9)")
print("  tutorial_dawn_dusk.png          — Dawn-dusk asymmetry (Section 10)")
print("  tutorial_ion_composition.png    — Ion fraction plot (Section 11)")
