# Changelog

## Unreleased

### Added
- `gcpm_v24` and `gcpm_v24.native` accept arrays for `time` and `kp`, so that a satellite track can be
  evaluated in one call. The result is identical to calling the function once for each point.
- The positions, `time` and `kp` are broadcast against each other with the NumPy rules, and the
  densities are returned in the broadcast shape, which can have any number of dimensions.
- `time` also accepts `datetime.date` (midnight UTC), timezone-aware datetimes, and strings with `Z` or
  a UTC offset. Times with a time zone are converted to UTC.
- `workers=N` for `gcpm_v24`, `gcpm_v24.native`, `plot_equator_slice` and `plot_meridian_slice` divides
  the points among N processes. The densities are the same as with `workers=1` to the last bit, also where
  the model carries a fit over from one point to the next on its field line: the points are divided only
  between different field lines, times or Kp. Compared with 1, 2, 3 and 8 workers: ten workloads (257,472
  values), and random pieces of field lines, also at the edge of the polar cap, with nearly every allowed
  division used (1.7 million points). With the AVX2 library an equatorial slice of
  25,284 points takes 0.15 s with 8 workers in place of 0.97 s, a meridional slice 0.07 s in place of
  0.43 s. The processes are started at the first such call (0.2 to 0.4 s), kept for later ones and end with
  the program. They are new Python interpreters that import the same copy of GCPM, so scripts need no
  `if __name__ == "__main__"` guard.
- `tests/test_fortran_reference.py` compares electron densities with the output of the four test
  programs of the original GCPM v2.4 Fortran (radial line, field line, equatorial plane, meridional
  planes; 936 points sampled into `tests/data/gcpm_v24_fortran_output.csv`). The reference was made
  with IRI-2007, so agreement is within tolerances and not exact: the equatorial plane beyond 6 R_E
  within 1% at 99% of the points, the radial line within 9% at 49 of 50 points, the meridional
  planes within 25% at 89% of the points and within a factor of 3 everywhere. Inside 6 R_E the
  equatorial reference is higher by a factor of up to 1.65, which is the seasonal and solar cycle
  term that the original code calculated only for the first point of a run (fixed in 0.2.0).
- A second library for x86-64 CPUs with AVX2, `gcpm_v24_avx2.so`. It is compiled from the same sources
  with `-mavx2 -ftree-vectorize` and, for Fortran, `-nostdinc`. Both libraries use `-ffp-contract=off`
  to keep results consistent when the compiler enables fused multiply-add by default.
  A calculation takes about 3/4 of the time (1.9 s in place of 2.6 s for 64,368 points on one core of a
  Xeon Gold 6140), and the densities are the same to the last bit: none of 257,472 values in slices,
  satellite tracks and random positions differs, with gfortran 7.5, 12.5 and 14.3. GCPM selects the
  AVX2 library automatically on supported CPUs unless `GCPM_AVX2=0` is set in the environment.
  `GCPM._loader._lib_name`, `_lib_path` and the benchmark report identify the library in use.

### Fixed
- Densities along field lines above the ionosphere were far too high: by a median factor of about
  3,000 off the equator at L 6 to 15, and by up to 10⁵, against the test output shipped with the
  GCPM v2.4 Fortran distribution (2002 day 185, 12 UT, Kp 1). In the tutorial meridional slice
  (2015-03-17T12:00, Kp 2) the density at ρ = 5, z = 4 R_E was 65 cm⁻³ and is now 2.3 cm⁻³, below the
  equatorial 18 cm⁻³. The cause was the IRI topside option. GCPM v2.4 calls IRI with the NeQuick
  topside; this package called IRI-2020 with its default, the IRI-cor2 topside with IRI's own
  plasmasphere extension, whose density falls much more slowly with height near 400 km. GCPM takes
  the slope of its field-aligned power law from the IRI topside at that height, so the power law
  carried ionospheric densities far out along the field line. `iri_sm.for` now selects NeQuick
  (`jf(29)` false). Affected: all densities above the F2 peak. On the equator beyond L 2 the change
  is below 0.1%. Sizes of the change in the pinned test points: −0.3% at L 2 on the equator, −4% to
  −12% at 600 to 6,400 km altitude at mid latitudes, −8% to −16% in the polar cap, a factor of 2
  lower at L 2.9 and 30° latitude at night, a factor of 25 lower in the trough to cap transition
  at r = 2, and a factor of 2 higher at 1,200 km altitude at L 1.2 near solar minimum. With the fix,
  568 points of the GCPM v2.4 output are reproduced with a median ratio of 0.98 (5th to 95th
  percentile 0.67 to 1.24, extremes 0.43 and 3.1, the largest at night). The remaining difference
  comes from IRI-2020 against IRI-2007, mainly the model for the height of the F2 peak, and at low
  L on the equator from the order-dependence fixes of 0.2.0, which that output predates.
- The plasmapause search converges on L-shells below about 1.8 near the June solstice. It returned
  NaN there (it ended the process before 0.2.0), mostly for Kp below 3 at 15 to 24 MLT, when the
  12-month sunspot number was below about 85 and the date within about 40 days of June 22; on
  1986-06-21 at Kp 0 this was 28% of the points at L 1.05 to 1.9 and 15 to 24 MLT. The search
  compared the trough with the inner plasmasphere using the seasonal and solar cycle term of the
  point's own L-shell at every L it visited. That term falls off with L, so for a point at low L it
  was up to 1.9 times too large, the inner plasmasphere curve stayed below the trough curve, and
  the search stepped inward without finding a crossing. The term is now evaluated at the L the
  search is at. Other densities are unchanged, except within the plasmapause, where 1 of 720
  sample points changed by more than 0.1% (0.7%).
- Densities are finite where the field-aligned bridge is steep. They were inf or NaN at 5 of 1,500
  sample points at L 1.06 to 1.35 (on L-shells 1.11 to 1.28, at 380 to 1,330 km altitude), and at
  `gcpm_v24.native(1.0579, 7.756, radians(-13.458), '2019-12-20T20:00', 7)` in 0.2.0. When the
  equatorial density on a field line is just below the IRI density at the foot of the bridge, the
  fitted power law has a large exponent (14 to 34 in these cases), and its coefficient
  `(an1-co)*ah1**alpha` overflowed single precision. The bridge is now evaluated as
  `anref*(href/height)**alpha + co`, the same function without the large coefficient. All other
  densities agree with the previous ones to within 2×10⁻⁵ (rounding).
- The field-aligned bridge reaches the equatorial density on field lines where the density rises
  with height. This is the case when the equatorial density at the top of a field line is above the
  IRI density at its foot: 18 of 1,500 sample points at L 1.06 to 1.35, most of them below L 1.2
  after sunset near solar minimum. The exponent of the power law fitted for this case had the
  wrong sign, so the density fell with height to `antransh**2/eq` at the equator instead of rising
  to the equatorial density `eq`. On 2009-01-10T03:00 at 19.5 MLT the equatorial profile had a dip
  to 12,100 cm⁻³ at L 1.16, between 38,000 at L 1.10 and 17,800 at L 1.25; it now falls steadily
  (34,600 cm⁻³ at L 1.16). Densities on these field lines rise by up to a factor of 3.4 in the
  sample, between about 350 km altitude and the equator. No other density changes.
- `rf2`, the radial distance of the F2 peak on a field line, has one type. It was `real*8` in
  `ne_iri_ps_trough` and `real` in `iri_ps_bridge`, which sets it, so the caller read a value near
  zero and its test for a point below the F2 peak was never true. No density changes: below the
  peak the blend that follows already gives the IRI density (2,220 sample points and 60 points on
  cached field lines are bit-identical).
- The time of day passed to the model is never more than 86,399,999 ms. A time within about 3 ms
  before midnight was rounded to 24.0 hours in single precision and passed as 86,400,000 ms.
  Densities do not change: the Fortran converts the milliseconds back to hours in single precision,
  which is 24.0 on the same day in both cases.
- A time string with ten or more decimals of a second and no UTC offset
  (`'2015-03-17T12:00:00.1234567890'`) is truncated to milliseconds. NumPy read it in a unit too
  fine for the date, and the model was evaluated for a date near 1970 without an error.

- Importing GCPM with a `gcpm_v24.so` built from older sources raises an `ImportError` that says how
  to rebuild it. The time argument and the IRI data directory changed after 0.2.0 but the function
  names did not, so an editable install that kept the 0.2.0 library ended the Python process or
  evaluated noon as midnight. The library now reports an interface version (`gcpm_abi_version`).
- Masked arrays (`numpy.ma`) are not read through their mask any more. A masked `time` or `kp` raises
  `ValueError`, and a masked position gives NaN like one that is not finite, also inside lists and
  object arrays. The data under the mask were used before.
- IRI's storm correction no longer reads outside its table of ap indices from 1958-01-01T12:00 to
  just before 1958-01-02T12:00, where fewer than 13 three-hourly values are available (`APF` in
  `irifun.for`). It is now left out there, as it already was before 12:00 on the first day. Densities
  in these 24 hours change, by -26% to +39% in a sample of 252 positions; all others are the same.
- `GCPM/_native/populate.sh`, the script that first copied the Fortran sources from the original
  distributions, no longer damages the tracked sources. Run without its source directory it
  emptied `gcpm/gcpm_v24.for` before failing; it now checks all inputs before writing anything.
  It also refuses to run without `--overwrite-tracked-sources`, because the tracked sources have
  been corrected since and the script would undo that, and it no longer copies `iri_sm.for` a
  second time without its compatibility fixes.
- `plot_equator_slice` and `plot_meridian_slice` evaluate the model at the centres of the cells
  they draw. When `dR` did not divide `2 * Rmax`, the centres were off by up to half the difference
  between `dR` and the actual cell width (0.0009 R_E for `Rmax=8, dR=0.3`). The number of cells is
  now the one that brings the width closest to `dR` (for `Rmax=2, dR=2.8` two cells, not one). Plots with a `dR` that divides `2 * Rmax`,
  such as the tutorial's, do not change.
- Both plot functions raise a `ValueError` that names `Rmax` and `dR` when no cell is outside the
  Earth or when `Rmax` or `dR` is not positive. They failed with "Invalid vmin or vmax". The message
  asks for a smaller `dR` when the cells are too coarse, and for a larger `Rmax` when it is at most
  1/√2 R_E, where even the corners of the grid are inside the Earth. A species that is zero everywhere is drawn as an empty panel.
- Without matplotlib installed, only the plot tests are skipped. The whole of `tests/test_gcpm.py`
  was skipped.
- Importing GCPM from a directory with a very long path raises `ImportError` with the lengths.
  IRI-2020 builds one file name in 256 characters, so the path of `GCPM/_native/` can have at
  most 236 bytes. With a longer path the first density calculation ended the Python process
  ("Cannot open file", with the name cut off).
- The data path is no longer copied past the end of the 512-character Fortran variable that
  receives it (`getlibpath_` in `gcpm_core.c`).
- Wheels contain only what the package needs at run time: the Python files, `gcpm_v24.so` and the
  IRI data files (68 files). They also contained the 68 Fortran and C source files and makefiles.
- A source distribution never contains a compiled `gcpm_v24.so` or object files. It took the
  library along when one had been built in the source tree. It now also contains `CHANGELOG.md`
  and the reference data of the tests.

### Changed
- `plot_equator_slice` and `plot_meridian_slice` draw cells of 0.1 R_E by default, as the slices of the
  GCPM v2.4 test programs, in place of 0.5 R_E. Pass `dR=0.5` for the old grid. The examples, the
  tutorial and its notebook use slices with 0.05 R_E and finer profiles, and their figures were made
  again. In section 9 of the tutorial the label "Sun" was at dawn; it is now at noon.
- A density takes about 1/200 of the time or less, and is the same to the last bit. For the slices of
  the tutorial (2015-03-17T12:00, Kp 2, cells of 0.1 R_E) one core of a Xeon Gold 6140 needs 0.06 ms per
  point in the equatorial plane and 0.03 ms in the meridional plane; it was 12.8 and 9.3 ms. Points
  with dates in mixed order need 0.1 ms (it was 13 ms). A slice of 100,000 points, which took 20 minutes,
  is calculated in about 6 seconds. The library is compiled with `-O2`; IRI's hmF2 model does each part
  of its calculation once and not up to 96 times; IRI is asked only for what GCPM uses (at and above
  the F2 peak, the topside; never temperatures and ion composition); values for recent locations at the
  same time are used again; and IRI's coefficient files are read only once. No calculation was
  approximated: 10,068 reference points and 14,400 points in mixed order are bit-identical to the previous
  version with gfortran 7.5, 12.5 and 14.3 on x86-64. The edits of the IRI sources are listed in
  `GCPM/_native/iri-2026/README.md`.
- A call for a single point takes about 0.06 ms in place of 0.17 ms (4 to 8 R_E on the equator, one core of
  a Xeon Gold 6140), because the Python part of a call takes 0.03 ms in place of 0.14 ms. Results,
  warnings and errors are the same. The arrays are handed to the library by address, and a scalar
  time, position or Kp is checked without NumPy's array functions.
- The bundled ionosphere model is IRI-2026 in place of IRI-2020. Sources and data files come from
  the iri2026 package (version 2026.1.0, <https://github.com/xnchu/iri2026>) and are in
  `GCPM/_native/iri-2026/`; the README in that directory lists the local edits: IRI finds
  its data files next to the library, and `APF` checks the length of the ap history correctly (see
  Fixed). IRI-2026 has one new data file,
  `ibp_emp_coeffs.dat`, and no `irirtam.for`; the other 56 data files are the same, so the
  supported dates do not change. `LICENSE-IRI.txt` is now part of the wheel and the source
  distribution.
- Densities do not change with IRI-2026. The IRI-2020 copy was already the version of September
  2025 (`irisub.for` 2020.34), and with the NeQuick topside IRI-2026 returns the same electron
  density, hmF2, Rz12 and F10.7. Compared point for point with the IRI-2020 build: 16,808 points
  on 11 dates from 1958-01-01 to 2028-11-30 at Kp 0 to 9, in the ionosphere (80 to 3,000 km),
  along field lines (L 1.5 to 7), in the equatorial plane (2 to 8 R_E), at high latitude and in
  fine height profiles through 350, 1,000 and 3,000 km; no value of the four densities differs
  in any region. The IRI-2026 in the library was also compared with the iri2026 package for 42
  cases (profiles from 80 to 2,000 km): all outputs are equal to the last bit.
- IRI no longer calculates three outputs that GCPM does not use: the spread-F probability
  (`jf(28)`), the plasma bubble probability (`jf(38)`, new in IRI-2026) and the sporadic-E
  probability (`jf(45)`, `jf(46)`). Densities are the same with and without them. Without the
  spread-F probability a point takes about 10 ms in place of 38 ms (16,808 points as above), and
  the test suite 90 s in place of 4 minutes.
- The tutorial figures and the notebook outputs are regenerated. Six figures are identical; four
  (equatorial slice, latitude profile, dawn-dusk, field-aligned) differ in a few pixels by at
  most 4 of 255 grey levels, because the previous figures were made right after the topside fix and
  before the later fixes listed under Fixed. The IRI-2020 build gives the same figures as the IRI-2026 build.
- N-dimensional position arrays give densities of the same shape. They were flattened before.
- Position arrays of the same size but different shapes are broadcast, or raise `ValueError` if that
  is not possible. They were flattened and paired in order before.
- Times are passed to the model as whole milliseconds. They were passed as hours in single precision
  and converted back, which could move a time by up to about 3 ms.
- The tutorial figures and the outputs in `examples/tutorial.ipynb` are regenerated with the
  NeQuick topside.
- The makefiles take the compilers from `CC` and `FC` (defaults `gcc` and `gfortran`), which can
  be set on the make command line, or through `GCPM_CC` and `GCPM_FC` for `pip install`. `CC` and
  `FC` in the environment are not used: module environments set them to compilers that cannot
  build the library.
- The build no longer passes `-fallow-argument-mismatch`, which gfortran before version 10 rejects.
  `--std=legacy` already implies it from gfortran 10 on (the object files are identical with and
  without it for gfortran 12.5 and 14.3), so the library now also builds with gfortran 7.5. The
  README states the tested versions: 7.5, 12.5 and 14.3.
- `tests/test_fortran_equiv.py` is now `tests/benchmark_fortran_programs.py`. It had no test
  functions and compared nothing with Fortran output; it times the grids of the Fortran test
  programs. It now runs the date of those programs (2002 day 185; it ran 2015-07-04 and reported
  2002 day 185), takes the date in its report from the date it runs, and has a `--quick` option.
  The date in the recorded report `tests/runtime_test2.md` is corrected to 2015 day 185.
- The IRI index files `apf107.dat` and `ig_rz.dat` are replaced by the versions of 2026-07-31 from
  <https://irimodel.org/indices/>. Measured Ap/F10.7 indices now end on 2026-07-28 (was 2025-08-18)
  and the supported dates on 2028-11-30 (was 2027-11-30). The layout of both files is unchanged.
  Densities are identical for dates up to 2024-09-30. They change from October 2024 on, where the
  new files revise the indices (Rz12 from 2024-11, IG12 from 2025-02, Ap from 2025-01-01): by less
  than 0.1% until the end of 2024, by -24% to +18% in the electron density during 2025, and by up
  to -33% from mid 2026 on, where the new files predict lower solar activity (IG12 for 2027-11 is
  32.6, was 63.6). These numbers are from 8 positions on 19 dates.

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
