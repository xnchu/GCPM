# GCPM — Global Core Plasma Model (Python)

A Python wrapper for the **Global Core Plasma Model (GCPM) v2.4** with integrated **IRI-2026** ionosphere model. GCPM provides electron and ion number densities (e⁻, H⁺, He⁺, O⁺) in the plasmasphere and inner magnetosphere.

**GCPM website:** <https://plasmasphere.nasa.gov/models/>

## Features

- Python interface to the GCPM v2.4 Fortran model via ctypes
- Vectorized computation over arrays of positions, times and Kp
- Two coordinate conventions: SM Cartesian and native dipole
- Built-in equatorial and meridional slice plotting
- Parallel calculation in several processes (`workers=N`)

## Requirements

- Python ≥ 3.8
- `numpy`, `matplotlib`
- `gfortran` and `gcc` (build-time only, for compiling the Fortran library). The build is tested
  with gfortran 7.5, 12.5 and 14.3; other Fortran compilers are not supported, because the build
  uses gfortran's options.

## Installation

```bash
git clone https://github.com/xnchu/GCPM.git
cd GCPM
pip install -e .
```

The Fortran shared library (`gcpm_v24.so`) is compiled automatically during installation, with the
`gfortran` and `gcc` found on the `PATH`. To use other ones, name them in `GCPM_FC` and `GCPM_CC`:

```bash
GCPM_FC=gfortran-14 GCPM_CC=gcc-14 pip install -e .
```

The `FC` and `CC` environment variables are not used, because on many systems they name compilers
that cannot build this library (Intel's `ifx`, for example). When building by hand, pass the
compilers to make: `make -C GCPM/_native FC=gfortran-14 CC=gcc-14`.

On x86-64 a second library, `gcpm_v24_avx2.so`, is compiled from the same sources with AVX2
instructions. GCPM uses it if the CPU has AVX2, and `gcpm_v24.so` on all other CPUs. Both give the same
densities to the last bit; with AVX2 a calculation takes about 3/4 of the time. Set `GCPM_AVX2=0` in the
environment before importing GCPM to use `gcpm_v24.so` in any case. This command shows which library is
in use (please include its output in bug reports):

```bash
python -c "from GCPM import _loader; print(_loader._lib_name, _loader._lib_path)"
```

The path of the installed package must not be very long: IRI-2026 limits the path of
`GCPM/_native/` to 236 bytes, and importing GCPM from a longer one raises `ImportError`.

After updating the sources of an editable install, run `pip install -e .` (or
`make -C GCPM/_native`) again. Importing GCPM with a library from an older version raises
`ImportError`.

## Quick Start

```python
from GCPM import gcpm_v24

# Compute densities at x=4 RE on the SM x-axis, equatorial plane
ne, nH, nHe, nO = gcpm_v24(
    x=4.0, y=0.0, z=0.0,
    time='2015-03-17T12:00', kp=1.0,
)
print(f"Electron density: {ne[0]:.1f} cm⁻³")
```

### Radial density profile (vectorized)

GCPM accepts arrays for batch computation. Here we compute densities along
a radial line from 1.5 to 8 R_E in the equatorial noon sector:

```python
import numpy as np

r = np.linspace(1.5, 8.0, 326)
ne, nH, nHe, nO = gcpm_v24(r, np.zeros_like(r), np.zeros_like(r),
                             time='2015-03-17T12:00', kp=2.0)
```

![Radial density profile](examples/figures/tutorial_radial_profile.png)

### Satellite track

Time and Kp can be arrays too, with one value per point:

```python
import numpy as np

n = 5
time = np.datetime64('2015-03-17T06:00') + np.arange(n) * np.timedelta64(10, 'm')
x = np.linspace(2.0, 4.0, n)
y = np.linspace(-1.0, 1.0, n)
z = np.linspace(0.0, 0.5, n)
kp = np.array([4.7, 4.7, 5.0, 5.3, 5.3])
ne, nH, nHe, nO = gcpm_v24(x, y, z, time, kp)  # each of shape (5,)
```

### Native dipole coordinates

An alternative interface using native dipole coordinates (`r`, MLT, SM latitude):

```python
# r=4 RE, MLT=12 (noon), latitude=0 (equator)
ne, nH, nHe, nO = gcpm_v24.native(
    r=4.0, amlt=12.0, alatr=0.0,
    time='2015-03-17T12:00', kp=1.0,
)
```

### Kp dependence — storm vs quiet plasmasphere

Higher Kp shrinks the plasmapause and reduces densities at large L-shells:

```python
r = np.linspace(2.0, 8.0, 301)
for kp_val in [1.0, 3.0, 5.0, 7.0]:
    ne, _, _, _ = gcpm_v24(r, np.zeros_like(r), np.zeros_like(r),
                            time='2015-03-17T12:00', kp=kp_val)
```

![Kp dependence](examples/figures/tutorial_kp_dependence.png)

### Built-in slice plots

The package provides built-in equatorial and meridional slice plotters that
create 2×2 panel plots of all four species:

```python
from GCPM import plot_equator_slice, plot_meridian_slice

# Equatorial slice
fig = plot_equator_slice(time='2015-03-17T12:00', kp=2.0, Rmax=8.0, dR=0.05)
fig.savefig("equatorial.png", dpi=150)

# Meridional slice at MLT=12 (noon-midnight)
fig = plot_meridian_slice(mlt=12.0, time='2015-03-17T12:00', kp=2.0, Rmax=6.0, dR=0.05)
fig.savefig("meridional.png", dpi=150)
```

| Equatorial slice | Meridional slice |
|:---:|:---:|
| ![Equatorial](examples/figures/tutorial_equatorial_slice.png) | ![Meridional](examples/figures/tutorial_meridional_slice.png) |

Both slices have cells of 0.05 R_E, 101,136 and 56,336 of them outside the Earth. On one core of a Xeon
Gold 6140 the densities take about 4 s and 1 s with AVX2 (0.04 and 0.02 ms per point), and 5 to 6 s and
1.5 s without. The time goes as 1/`dR`².

### Several processes

`gcpm_v24`, `gcpm_v24.native` and the two slice plotters take `workers=N`, which divides the points
among N processes:

```python
ne, nH, nHe, nO = gcpm_v24(x, y, z, time, kp, workers=8)
fig = plot_equator_slice(time='2015-03-17T12:00', kp=2.0, Rmax=8.0, dR=0.05, workers=8)
```

The densities are the same as with `workers=1`, to the last bit. Times measured with the AVX2 library on a
Xeon Gold 6140 node shared with other users, for slices with cells of 0.1 R_E out to 8 R_E (25,284 points) and for 1,500 points
of a satellite track:

| `workers` | 1 | 2 | 4 | 8 |
|---|---|---|---|---|
| Equatorial slice (s) | 0.97 | 0.50 | 0.26 | 0.15 |
| Meridional slice (s) | 0.43 | 0.22 | 0.12 | 0.07 |
| Track, 1 point per minute (ms) | 72 | 39 | 21 | 12 |

How much is gained depends on the points: the model links successive points on the same or nearly the same
field line, and these stay in one process, so one long field line does not get faster. The first call
that uses workers also starts them, which took 0.2 to 0.4 s here. They are kept for later calls and end
with the program. A call with fewer than 64 points runs in the calling process. More workers than CPU
cores do not help.

The call works in scripts without an `if __name__ == "__main__"` guard, and in threads. A forked process
starts workers of its own; it must not be forked while another thread is inside a GCPM call, with workers
or without, because its own first call would then wait forever. If the worker processes cannot be started,
or if one ends unexpectedly, the call raises `RuntimeError`, and the next call starts new ones.

### More examples

### Field-aligned density at constant L-shell

Compute density along a dipole field line at L=3, where `r = L cos²(λ)`:

```python
import numpy as np

L_shell = 3.0
lat_deg = np.linspace(-60, 60, 481)
lat_rad = np.deg2rad(lat_deg)
r = L_shell * np.cos(lat_rad) ** 2  # dipole field line

# Skip points inside the Earth
mask = r >= 1.0
ne, nH, nHe, nO = gcpm_v24.native(
    r[mask], np.full(mask.sum(), 12.0), lat_rad[mask],
    time='2015-03-17T12:00', kp=2.0,
)
```

| Field-aligned profile (L=3) | Dawn-dusk asymmetry |
|:---:|:---:|
| ![Field-aligned](examples/figures/tutorial_field_aligned.png) | ![Dawn-dusk](examples/figures/tutorial_dawn_dusk.png) |

The full tutorial (`examples/tutorial.py`) also demonstrates:

- MLT scan at fixed radial distance
- Latitude profiles at constant r
- Ion composition fractions vs radial distance
- Custom single-panel 2D visualizations

Run the full tutorial:

```bash
python examples/tutorial.py
```

## API Reference

### `gcpm_v24(x, y, z, time, kp=1.0, verbose=False, workers=1)`

Compute plasma densities at SM Cartesian positions.

| Parameter | Type | Description |
|-----------|------|-------------|
| `x, y, z` | float or array | SM Cartesian coordinates (R_E) |
| `time` | datetime64, datetime, date, str, or array of these | UTC date/time (strings in ISO-8601, e.g. `'2015-03-17T12:00'`) |
| `kp` | float or array | Kp geomagnetic index (0–9, default 1.0) |
| `verbose` | bool | Print the progress (default `False`) |
| `workers` | int | Number of processes, see [Several processes](#several-processes) (default 1) |

**Returns:** `(ne, nH, nHe, nO)` — number densities in cm⁻³ as float32 arrays. Positions that are not
finite or are masked (`numpy.ma`) give NaN, as would a point where the model's plasmapause search failed to converge.

**Shapes:** the positions, `time` and `kp` are broadcast against each other with the NumPy rules, and
the returned arrays have the broadcast shape. For example, `x` of shape `(3, 1)` and `time` of shape
`(4,)` give densities of shape `(3, 4)`. If all inputs are scalars the shape is `(1,)`. Inputs that
cannot be broadcast raise `ValueError`.

**Time zone:** a datetime or string without a time zone is taken as UTC. A timezone-aware datetime
(including `pandas.Timestamp`) and a string with `Z` or a UTC offset (`'2015-03-17T14:00+02:00'`) are
converted to UTC. A `datetime.date` is midnight UTC of that day. Times are truncated to milliseconds.
Any other type, such as an integer, raises `TypeError`.

**Date range:** `time` must be from 1958-01-01 to 2028-11-30, the range of the IRI-2026 solar index file
shipped with the package; if any time is outside it the call raises `ValueError`, as it does for a Kp
outside 0–9, a `NaT`, or a masked `time` or `kp`. Measured Ap/F10.7 indices end on 2026-07-28; later dates give one warning per
call because IRI-2026 uses predicted values for them.

The index files are `apf107.dat` and `ig_rz.dat` in `GCPM/_native/iri-2026/`, in the version of
2026-07-31 from <https://irimodel.org/indices/>. The IRI project replaces them about twice a year. To
update, replace the two files; the package reads both dates from them, and no rebuild is needed.
An update changes densities from a few months before the end of the old measured indices onwards,
because provisional and predicted indices are replaced by measured ones.

**Threads:** calls from several threads are safe but run one at a time, because the Fortran library
keeps its state in static memory. Use `workers` to run in parallel.

### `gcpm_v24.native(r, amlt, alatr, time, kp=1.0, verbose=False, workers=1)`

Same as above but in native dipole coordinates: `r` (R_E), `amlt` (MLT in hours), `alatr` (latitude, radians).
MLT is periodic and is wrapped into [0, 24), so `amlt=-6` is the same as `amlt=18`.

### `plot_equator_slice(time, kp=1.0, Rmax=10.0, dR=0.1, ...)`

Generate a 2×2 panel plot of all four species in the equatorial plane.

### `plot_meridian_slice(mlt, time, kp=1.0, Rmax=8.0, dR=0.1, ...)`

Generate a 2×2 panel plot of all four species in a meridional plane at fixed MLT.

## IRI settings

GCPM calls IRI-2026 with the settings the IRI Working Group recommends, with these exceptions, set in
`GCPM/_native/gcpm/iri_sm.for`:

- Topside: NeQuick (`jf(29)` and `jf(30)` false), as in the GCPM v2.4 distribution, in place of the IRI
  default IRI-cor2.
- Switched off because GCPM does not use them: electron and ion temperatures (`jf(2)`), ion composition
  (`jf(3)`), messages (`jf(34)`), ion drift (`jf(21)`), spread-F probability (`jf(28)`), plasma bubble
  probability (`jf(38)`) and sporadic-E probability (`jf(45)`, `jf(46)`). They do not affect the electron density.

The IRI Working Group asks that settings other than the defaults be stated in publications.

## References

- **GCPM:** Gallagher, D. L., P. D. Craven, and R. H. Comfort (2000), Global core plasma model, *J. Geophys. Res.*, 105(A8), 18819–18833, doi:10.1029/1999JA000241.
- **IRI-2026:** Bilitza, D., M. Pezzopane, V. Truhlik, D. Altadill, B. W. Reinisch, and A. Pignalberi (2022), The International Reference Ionosphere model: A review and description of an ionospheric benchmark, *Reviews of Geophysics*, 60(4), doi:10.1029/2022RG000792. IRI-2026 Fortran release: D. Bilitza and the COSPAR/URSI IRI Working Group, <https://irimodel.org/IRI-2026/>.
- **IRI-2026 sources in this package:** from the iri2026 package, version 2026.1.0, <https://github.com/xnchu/iri2026>; see `GCPM/_native/iri-2026/README.md` for the local edits.

## License

BSD 3-Clause License. See [LICENSE](LICENSE) for details. The IRI sources and data are covered by
`GCPM/_native/iri-2026/LICENSE-IRI.txt`.
