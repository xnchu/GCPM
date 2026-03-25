"""
Generate an equatorial slice plot of GCPM plasma densities.

Produces a 2x2 panel plot showing ne, H+, He+, O+ in the SM x-y plane.
"""
from GCPM import plot_equator_slice

fig = plot_equator_slice(
    time='2015-03-17T12:00',
    kp=2.0,
    Rmax=8.0,
    dR=0.25,
)

fig.savefig("equatorial_slice.png", dpi=150, bbox_inches="tight")
print("Saved equatorial_slice.png")
