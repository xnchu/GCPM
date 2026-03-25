# GCPM v2.4 Fortran Test Runtime Results

Measured on 2026-03-24, macOS (Apple Silicon), gfortran (Homebrew).

## test_gcpm_V24_radialline.for

Computes electron density along a radial line at fixed latitude and MLT.

| Parameter | Value |
|-----------|-------|
| Date/Time | 2002 day 185, 12:00 UTC |
| Kp | 4.0 |
| Latitude | 45.0 deg |
| MLT | 16.0 h |
| Range | r = 1.011 to 10.0 Re (step 0.02) |
| Grid points | 450 |
| Output | `test_radial.txt` (23 KB) |

| Metric | Time |
|--------|------|
| Wall clock | 4.308 s |
| User CPU | 1.520 s |
| System | 1.077 s |

## test_gcpm_V24_fieldaligned.for

Computes electron density along a dipole field line.

| Parameter | Value |
|-----------|-------|
| Date/Time | 2002 day 185, 12:00 UTC |
| Kp | 0.7 |
| MLT | 23.74 h |
| L-shell | 1.107 |
| Latitude step | 0.001 rad |
| Grid points | 589 |
| Output | `test_fieldaligned.txt` (30 KB) |

| Metric | Time |
|--------|------|
| Wall clock | 1.271 s |
| User CPU | 0.714 s |
| System | 0.347 s |

---

## test2D_gcpm_V24_equatorial_slice.for

Computes electron density on a 201x201 Cartesian grid in the equatorial plane (latitude = 0).

| Parameter | Value |
|-----------|-------|
| Date/Time | 2002 day 185, 12:00 UTC |
| Kp | 0.7 |
| Grid | x, y from -10.0 to 10.0 Re (step 0.1) |
| Grid points | 40,401 (201 x 201) |
| Output | `test_equatorial.bin` (158 KB, binary) |

| Metric | Time |
|--------|------|
| Wall clock | 5 min 22.4 s |
| User CPU | 3 min 36.3 s |
| System | 1 min 34.7 s |

## test2D_gcpm_V24_meridianal_slice.for

Computes electron density on a 201x201 grid in meridional planes, looping over 24 MLT hours (0-23 h). Produces one binary file per MLT slice.

| Parameter | Value |
|-----------|-------|
| Date/Time | 2002 day 185, 12:00 UTC |
| Kp | 1.0 |
| Grid | x, z from -10.0 to 10.0 Re (step 0.1) |
| Grid points | 969,624 (201 x 201 x 24 slices) |
| Output | 24 files: `gcpm_v24_meridian_XXh_YYh_kp1p0.bin` (158 KB each) |

| Metric | Time |
|--------|------|
| Wall clock | 49 min 5.3 s |
| User CPU | 34 min 4.3 s |
| System | 14 min 4.6 s |

---

## Summary

| Test | Grid points | Wall clock | Per-call avg |
|------|-------------|------------|--------------|
| radialline | 450 | 4.31 s | ~9.6 ms |
| fieldaligned | 589 | 1.27 s | ~2.2 ms |
| equatorial_slice | 40,401 | 5 min 22 s | ~8.0 ms |
| meridianal_slice | 969,624 | 49 min 5 s | ~3.0 ms |

## Notes

- All tests produced benign `IEEE_UNDERFLOW_FLAG` warnings during execution.
- The radial test takes longer per call because it samples higher Kp (4.0 vs 0.7) and extends to r = 10 Re, exercising more of the model.
- The meridional test has lower per-call average than equatorial because many grid points fall inside r < 1 Re (Earth's interior) and are skipped.
- Build scripts: `src/gcpm_v24/build_test1d.sh` (1D tests), `src/gcpm_v24/build_test2d.sh` (2D tests)
