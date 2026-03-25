# Changelog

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
