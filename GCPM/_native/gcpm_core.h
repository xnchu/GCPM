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

/* Global path variable for IRI-2020 data files */
char *gcpm_lib_path;

/* Data path bridge */
void setlibpath(const char *path);
void getlibpath_(char *libpath, int *lp, long int n);

/* Fortran external — gfortran name-mangling appends underscore */
extern void gcpm_v24_(int *itime, float *r, float *amlt, float *alatr,
                      float *akp, float *outn);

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
