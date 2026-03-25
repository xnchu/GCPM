"""
Basic usage of the GCPM Python package.

Computes plasma densities at several radial distances along the SM x-axis
during the 2015 St. Patrick's Day storm.
"""
import numpy as np
from GCPM import gcpm_v24

# Storm conditions: 2015-03-17, 12 UT, Kp=7
time = '2015-03-17T12:00'
kp = 7.0

# Radial profile along the SM x-axis (equatorial, noon sector)
r_values = np.arange(2.0, 8.0, 0.5)
x = r_values
y = np.zeros_like(x)
z = np.zeros_like(x)

ne, nH, nHe, nO = gcpm_v24(x, y, z, time, kp=kp)

print(f"GCPM v2.4 — Time: {time}, Kp: {kp}")
print(f"{'R (RE)':>8}  {'ne':>12}  {'nH+':>12}  {'nHe+':>12}  {'nO+':>12}")
print("-" * 62)
for i, r in enumerate(r_values):
    print(f"{r:8.1f}  {ne[i]:12.1f}  {nH[i]:12.1f}  {nHe[i]:12.1f}  {nO[i]:12.1f}")
