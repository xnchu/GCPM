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
| `irisub.for` | `IRI_SUB` | `ccir*.asc`, `ursi*.asc` (four `OPEN` statements) |

`irisub.for` also opens `messages.txt`, an output file, in the current directory. That statement is
not edited. It is reached only with `jf(34)` true and `jf(12)` false, which GCPM does not use.

In `irifun.for`, `APF` counts the 3-hourly ap values before the current day as `(is-1)*8`, as
`APFMSIS` does. It was `is*8`, one day too many, so that from 1958-01-01T12 to 1958-01-02T12 the
check for 13 available values passed and `AAP(0,...)`, outside the array, was read. In that interval
`APF` now returns `IAP(1)=-5`, its existing answer for a date without enough history, and IRI leaves
out the foF2 storm correction. The first time with 13 values is 1958-01-02T12.

The other sources and all data files are unchanged.

## Compilation

`makefile` compiles the sources with
`gfortran -w -c -fPIC -std=legacy -fno-automatic`. It is called by `../Makefile`.
