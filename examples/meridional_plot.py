"""
Generate a meridional slice plot of GCPM plasma densities.

Produces a 2x2 panel plot showing ne, H+, He+, O+ in the noon-midnight
meridional plane (MLT=12).
"""
from GCPM import plot_meridian_slice

fig = plot_meridian_slice(
    mlt=12.0,
    time='2015-03-17T12:00',
    kp=2.0,
    Rmax=6.0,
    dR=0.25,
)

fig.savefig("meridional_slice.png", dpi=150, bbox_inches="tight")
print("Saved meridional_slice.png")
