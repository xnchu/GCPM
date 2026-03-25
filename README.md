# GCPM — Global Core Plasma Model (Python)

A Python wrapper for the **Global Core Plasma Model (GCPM) v2.4** with integrated **IRI-2020** ionosphere model. GCPM provides electron and ion number densities (e⁻, H⁺, He⁺, O⁺) in the plasmasphere and inner magnetosphere.

**GCPM website:** <https://plasmasphere.nasa.gov/models/>

## Features

- Python interface to the GCPM v2.4 Fortran model via ctypes
- Vectorized computation over arrays of positions
- Two coordinate conventions: SM Cartesian and native dipole
- Built-in equatorial and meridional slice plotting

## Requirements

- Python ≥ 3.8
- `numpy`, `matplotlib`
- `gfortran` and `gcc` (build-time only, for compiling the Fortran library)

## Installation

```bash
git clone https://github.com/xnchu/GCPM.git
cd GCPM
pip install -e .
```

The Fortran shared library (`gcpm_v24.so`) is compiled automatically during installation.

## Quick Start

```python
from GCPM import gcpm_v24

# Compute densities at x=3 RE on the SM x-axis, equatorial plane
ne, nH, nHe, nO = gcpm_v24(3.0, 0.0, 0.0, 20150317, 12.0, kp=2.0)
print(f"Electron density: {ne[0]:.1f} cm⁻³")
```

### Native dipole coordinates

```python
import numpy as np

# r=4 RE, MLT=12 (noon), latitude=0 (equator)
ne, nH, nHe, nO = gcpm_v24.native(4.0, 12.0, 0.0, 20150317, 12.0, kp=2.0)
```

### Plotting

```python
from GCPM import plot_equator_slice, plot_meridian_slice

# Equatorial slice
fig = plot_equator_slice(20150317, 12.0, kp=2.0, Rmax=8.0, dR=0.5)
fig.savefig("equatorial.png", dpi=150)

# Meridional slice at MLT=12 (noon-midnight)
fig = plot_meridian_slice(12.0, 20150317, 12.0, kp=2.0)
fig.savefig("meridional.png", dpi=150)
```

## API Reference

### `gcpm_v24(x, y, z, date, ut, kp=1.0, verbose=False)`

Compute plasma densities at SM Cartesian positions.

| Parameter | Type | Description |
|-----------|------|-------------|
| `x, y, z` | float or array | SM Cartesian coordinates (R_E) |
| `date` | int | Date as `yyyymmdd` (year ≥ 2010 required by IRI-2020) |
| `ut` | float | Universal Time in decimal hours |
| `kp` | float | Kp geomagnetic index (0–9, default 1.0) |

**Returns:** `(ne, nH, nHe, nO)` — number densities in cm⁻³ as float32 arrays.

### `gcpm_v24.native(r, amlt, alatr, date, ut, kp=1.0, verbose=False)`

Same as above but in native dipole coordinates: `r` (R_E), `amlt` (MLT, 0–24 h), `alatr` (latitude, radians).

### `plot_equator_slice(date, ut, kp=1.0, Rmax=10.0, dR=0.5, ...)`

Generate a 2×2 panel plot of all four species in the equatorial plane.

### `plot_meridian_slice(mlt, date, ut, kp=1.0, Rmax=8.0, dR=0.5, ...)`

Generate a 2×2 panel plot of all four species in a meridional plane at fixed MLT.

## References

- **GCPM:** Gallagher, D. L., P. D. Craven, and R. H. Comfort (2000), Global core plasma model, *J. Geophys. Res.*, 105(A8), 18819–18833, doi:10.1029/1999JA000241.
- **IRI-2020:** Bilitza, D., et al. (2022), The International Reference Ionosphere model: A review and description of an updated model, *Advances in Space Research*, 69(3), 1560–1588, doi:10.1016/j.asr.2021.09.005.

## License

BSD 3-Clause License. See [LICENSE](LICENSE) for details.
