# Changelog

## [0.2.0] — 2026-12-29

Densities from this version differ from 0.1.0 wherever 0.1.0 results depended on evaluation order.

### Fixed
- Densities no longer depend on which points were evaluated earlier, in the same call or in previous
  calls. The inner plasmasphere solar cycle and seasonal term, which depends on L, was calculated only
  for the first point at each time and reused for all others (differences of 20% or more). The
  equatorial ionosphere-plasmasphere bridge had the same problem.
- The field-aligned bridge no longer reuses the density offset of an earlier point. This changed
  densities by up to a factor of 2 at L below about 1.4 near solar minimum.
- He⁺ and H⁺ densities no longer use the F10.7 of another date after a polar cap evaluation.
- Dates outside the range of the IRI-2020 solar index file (1958-01-01 to 2027-11-30) raise
  `ValueError`. They returned NaN and could also make the next valid call return NaN.
- Calling the model from several threads no longer crashes; calls are run one at a time.
- Positions that are not finite return NaN in both interfaces. A NaN `amlt` crashed the interpreter.
- When the plasmapause search does not converge, the point returns NaN. It used to end the Python
  process. Valid inputs can reach this, e.g. Kp 0, L 1.2, MLT 21.5 at 1986-06-21T00:00.
- The native library builds with a parallel make (`make -j`, or `-j` in `MAKEFLAGS`). The link step
  could start before the objects were compiled.
- Wheels are tagged for the platform they were built on (`py3-none-<platform>`) instead of
  `py3-none-any`, since they contain the compiled library.
- The `examples` directory is no longer installed as a top-level package.

### Changed
- The tutorial figures and the outputs in `examples/tutorial.ipynb` are regenerated with this version.
- `gcpm_v24.native` wraps `amlt` into [0, 24) and no longer warns about values outside that range.
- Dates after the last measured Ap/F10.7 record (2025-08-18) give a `UserWarning`.

## [0.1.0] — 2024

Initial release of the GCPM Python package.

### Added
- Python ctypes interface to GCPM v2.4 Fortran model
- SM Cartesian (`gcpm_v24`) and native dipole (`gcpm_v24.native`) coordinate conventions
- Integrated IRI-2020 ionosphere model
- Vectorized computation over arrays of positions
- Equatorial slice plotting (`plot_equator_slice`)
- Meridional slice plotting (`plot_meridian_slice`)
- Comprehensive test suite with physical validation tests
- Input validation for date, UT, and Kp parameters
