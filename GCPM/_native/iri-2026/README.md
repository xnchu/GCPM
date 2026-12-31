# IRI-2026 sources and data

The files in this directory come from the iri2026 package (https://github.com/xnchu/iri2026),
commit `24d8c62`, version 2026.1.0:

- `*.for` from `src/iri2026/src/`
- `*.dat`, `*.asc` from `src/iri2026/data/`
- `LICENSE-IRI.txt` from the root of that repository

That package is the official IRI-2026 distribution (irimodel.org) with these patches:

- `irisub.for`: `xibp` and `f1pb` are set to -1 where they were used without a value
- `irisub.for`: `oarr(100)` holds foF2
- `irisub.for`: `KONSOL=0`, so messages go to standard error
- `igrf.for`, `irifun.for`, `irisub.for`: four `error stop` statements in place of silent returns
  when a data file cannot be read or the date is outside the range of `ig_rz.dat`

## Local edits

IRI-2026 opens its data files by bare name in the current directory. Here each name is preceded by
the path of this directory: `getlibpath` (`../gcpm_core.c`) returns the path of `_native/`, to which
`iri-2026/` and the file name are appended.

| File | Routine | Data files |
|---|---|---|
| `igrf.for` | `GETSHC` | `dgrf*.dat`, `igrf*.dat` |
| `irifun.for` | `read_data_SD` | `mcsat*.dat` |
| `irifun.for` | `read_ig_rz` | `ig_rz.dat` |
| `irifun.for` | `readapf107` | `apf107.dat` |
| `irifun.for` | `IBPLOD` | `ibp_emp_coeffs.dat` |
| `irifun.for` | `F2COEF` | `ccir*.asc`, `ursi*.asc` (these were four `OPEN` statements in `IRI_SUB`, `irisub.for`) |

`irisub.for` also opens `messages.txt`, an output file, in the current directory. That statement is
not edited. It is reached only with `jf(34)` true and `jf(12)` false, which GCPM does not use.

In `irifun.for`, `APF` counts the 3-hourly ap values before the current day as `(is-1)*8`, as
`APFMSIS` does. It was `is*8`, one day too many, so that from 1958-01-01T12 to 1958-01-02T12 the
check for 13 available values passed and `AAP(0,...)`, outside the array, was read. In that interval
`APF` now returns `IAP(1)=-5`, its existing answer for a date without enough history, and IRI leaves
out the foF2 storm correction. The first time with 13 values is 1958-01-02T12.

### Edits for speed

IRI takes nearly all the time of GCPM. With the following edits, `-O2` and the shortcuts in
`../gcpm/iri_sm.for`, GCPM is more than 200 times faster in the tutorial's slices than with the
original compiled without optimisation. The edits do not change the results: densities from GCPM are
the same to the last bit. The edits are marked with comments that start with `GCPM:`.

- `irifun.for`, `model_hmF2` to `fun_Akp_UT` (hmF2 model of Shubin, 2015): the spherical functions of
  the location are calculated once and not 96 times, the coefficients are not copied (their array is
  transposed, in the common block `coefSD`), and what does not depend on the input is calculated on the
  first call. The terms of all sums are added in the original order and rounded to `real*4` at the same
  places. `hmF2_med_SD` and `fun_hmF2_SD` were merged into `SDMF2` and the new `sum_SD`.
- `irifun.for`, `GAMMA1` (maps of foF2 and M(3000)F2): divided into `GAMCOF`, the Fourier series in time,
  and `GAMSUM`, the sum over the functions of the location. The new `F2MAPS`, which `IRI_SUB` calls in
  place of `FOUT` and `XMOUT`, repeats the first part only when the time or the coefficients change.
- `irifun.for`, new `F2COEF`, and `igrf.for`, `GETSHC`: the coefficient files are read once and kept in
  memory. They were read again at every change of the month or the day.
- `irisub.for`, `IRI_SUB`: the variable `igcpm` in the common block `gcpmsw`, which `../gcpm/iri_sm.for`
  sets, selects what is calculated: everything as in the original (0), only hmF2 (1), or only the
  electron density at one height (2 and 3). With 2, only the parameters of the topside are calculated
  first, and the complete profile only if the height is below hmF2. The variables by
  which `IRI_SUB` decides what to calculate again at the next call (date, UT, month of the maps) are the
  same in all cases. With `igcpm` greater than 0, elements of `OUTF`
  and `OARR` that GCPM does not read are not set.

`gcpm_set_shortcuts(0)` (`../gcpm_core.c`) makes GCPM call `IRI_SUB` with `igcpm` = 0;
`test_shortcuts_do_not_change_the_densities` in `tests/test_gcpm.py` compares the two.

The other sources and all data files are unchanged.

## Compilation

`makefile` compiles the sources with
`gfortran -O2 -w -c -fPIC -std=legacy -fno-automatic`. It is called by `../Makefile`. With `-O2` the
densities are the same to the last bit as without optimisation (x86-64; gfortran 7.5, 12.5 and 14.3).
Do not add `-Ofast` or `-ffast-math`, which change the order of operations, or `-march=native`, which
makes the results depend on the computer the library is built on.

On x86-64 the sources are compiled a second time for `gcpm_v24_avx2.so`, with
`-mavx2 -ffp-contract=off -ftree-vectorize` added (`AVX2_FLAGS` in `../Makefile`); the object files go
to `avx2/`. The densities are the same to the last bit as those of `gcpm_v24.so`. This needs
`-ffp-contract=off`, and no `-mfma`: with fused multiply-add most densities change. Do not use `-O3`
either: gfortran then calls the vector versions of `sin`, `cos` and `pow` in glibc, which may round
differently, and it is hardly faster. For the same reason the Fortran of this library is compiled with
`-nostdinc`: gfortran 10 and later then does not read the glibc file that declares those vector versions.
