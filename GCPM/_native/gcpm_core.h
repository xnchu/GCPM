/*
 * gcpm_core.h — C wrapper header for GCPM v2.4 Python package
 * Author: Xiangning Chu (chuxiangning_at_gmail.com)
 */
#ifndef GCPM_CORE_H
#define GCPM_CORE_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

/* Version of the interface between this library and _loader.py. Increase it here
   and in _loader.py (_ABI_VERSION) when the arguments of an exported function or
   the layout of the data directory change, because the symbol names do not show
   such a change. Libraries up to GCPM 0.2.0 have no gcpm_abi_version.
   2: time of day as int milliseconds (was float hours), data in iri-2026/. */
#define GCPM_ABI_VERSION 2
int gcpm_abi_version(void);

/* 1 if the CPU and the operating system support AVX2, 0 if not or if the CPU is
   not x86-64. _loader.py asks gcpm_v24.so before it loads gcpm_v24_avx2.so. */
int gcpm_cpu_has_avx2(void);

/* Global path variable for IRI-2026 data files */
char *gcpm_lib_path;

/* Data path bridge */
void setlibpath(const char *path);
void getlibpath_(char *libpath, int *lp, long int n);

/* Fortran external — gfortran name-mangling appends underscore */
extern void gcpm_v24_(int *itime, float *r, float *amlt, float *alatr,
                      float *akp, float *outn);

extern void iri_sm_shortcuts_(int *ion);

/* For the tests: turn the shortcuts of iri_sm (gcpm/iri_sm.for) off (on = 0) or
   on again (the default). They only save time; the densities are the same. */
void gcpm_set_shortcuts(int on);

/* In both interfaces ms is the time of day (UTC) in milliseconds, one per point */

/* SM Cartesian interface */
void GCPM_v24(float *x, float *y, float *z,
              int *year, int *doy, int *ms,
              float *kp, int n,
              float *ne, float *nH, float *nHe, float *nO,
              int verbose);

/* Native dipole interface */
void GCPM_v24_native(float *r, float *amlt, float *alatr,
                     int *year, int *doy, int *ms,
                     float *kp, int n,
                     float *ne, float *nH, float *nHe, float *nO,
                     int verbose);

#endif /* GCPM_CORE_H */
