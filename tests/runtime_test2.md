# GCPM v2.4 Python Test Runtime Results

Measured on 2026-03-24, Darwin (arm64), Python 3.10.19, NumPy 1.26.4.

Run times of the Python interface on the grids of the Fortran test programs, written by
`tests/benchmark_fortran_programs.py` (then named `test_fortran_equiv.py`). The run used
2015-07-04T12:00; the report first gave the date of the Fortran programs, 2002 day 185, by mistake.
The densities were not compared with Fortran output.

## test_radialline (1-D radial)

Computes electron density along a radial line at fixed latitude and MLT.

| Parameter | Value |
|-----------|-------|
| Date/Time | 2015 day 185, 12:00 UTC |
| Kp | 4.0 |
| Latitude | 45.0 deg |
| MLT | 16.0 h |
| Range | r = 1.011 to 10.0 Re (step 0.02) |
| Grid points | 451 |
| Output | `test_radial.txt` (18 KB) |

| Metric | Time |
|--------|------|
| Wall clock | 2.973 s |

## test_fieldaligned (1-D field-aligned)

Computes electron density along a dipole field line.

| Parameter | Value |
|-----------|-------|
| Date/Time | 2015 day 185, 12:00 UTC |
| Kp | 0.7 |
| MLT | 23.74 h |
| L-shell | 1.107 |
| Latitude step | 0.001 rad |
| Grid points | 590 |
| Output | `test_fieldaligned.txt` (24 KB) |

| Metric | Time |
|--------|------|
| Wall clock | 13.565 s |

## test_equatorial_slice (2-D equatorial)

Computes electron density on a 201×201 equatorial grid.

| Parameter | Value |
|-----------|-------|
| Date/Time | 2015 day 185, 12:00 UTC |
| Kp | 0.7 |
| Latitude | 0.0 deg (equatorial) |
| Grid | 201×201 (x,y from −10 to 10 Re, step 0.1) |
| Grid points | 40401 |
| Output | `test_equatorial.bin` (157 KB) |

| Metric | Time |
|--------|------|
| Wall clock | 1220.666 s |

## test_meridional_slices (2-D meridional × 24 MLT)

Computes electron density on 24 meridional planes (201×201 each).

| Parameter | Value |
|-----------|-------|
| Date/Time | 2015 day 185, 12:00 UTC |
| Kp | 1.0 |
| Grid | 201×201 per plane (x,z from −10 to 10 Re, step 0.1) |
| MLT planes | 24 (0 h – 23 h) |
| Grid points | 969624 |
| Output | 24 × gcpm_v24_meridian_*.bin (3787 KB total) |

| Metric | Time |
|--------|------|
| Wall clock | 4340.905 s |

## Summary

| Test | Grid points | Wall clock | Per-call avg |
|------|-------------|------------|--------------|
| radialline | 451 | 2.97 s | ~6.6 ms |
| fieldaligned | 590 | 13.57 s | ~23.0 ms |
| equatorial | 40401 | 1220.67 s | ~30.2 ms |
| meridional | 969624 | 4340.90 s | ~4.5 ms |

## Notes

- Python wrapper calls the same Fortran shared library (`gcpm_v24.so`) via ctypes.
- Timings include only the `gcpm_v24.native()` call, not I/O.
- The vectorised ctypes interface passes all grid points in a single call.
