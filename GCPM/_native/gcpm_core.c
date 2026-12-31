/*
 * gcpm_core.c — C wrapper for GCPM v2.4 Python package
 * Author: Xiangning Chu (chuxiangning_at_gmail.com)
 */
#include "gcpm_core.h"

int gcpm_abi_version(void) {
    return GCPM_ABI_VERSION;
}

int gcpm_cpu_has_avx2(void) {
#if defined(__x86_64__)
    __builtin_cpu_init();
    return __builtin_cpu_supports("avx2") ? 1 : 0;
#else
    return 0;
#endif
}

void gcpm_set_shortcuts(int on) {
    iri_sm_shortcuts_(&on);
}

/* ------------------------------------------------------------------ */
/* Data path bridge: Python sets path; IRI-2026 Fortran reads it back  */
/* ------------------------------------------------------------------ */

void setlibpath(const char *path) {
    int l = strlen(path);
    if (gcpm_lib_path == NULL) {
        gcpm_lib_path = (char *) malloc(sizeof(char) * (l + 1));
    } else {
        gcpm_lib_path = (char *) realloc(gcpm_lib_path, sizeof(char) * (l + 1));
    }
    strcpy(gcpm_lib_path, path);
}

/* Called internally by IRI-2026 Fortran to discover data file location.
   gfortran appends underscore: getlibpath_ satisfies CALL GETLIBPATH().
   IRI-2026 constructs paths as TRIM(libpath)//'iri-2026/'//filename,
   so libpath must point to the _native/ directory, not _native/iri-2026/. */
void getlibpath_(char *libpath, int *lp, long int l) {
    /* l is the length of the Fortran CHARACTER variable (512 in IRI-2026).
       A longer path is cut to it, so that nothing is written past the
       variable; the Python loader refuses such paths before they get here.
       The length is read as int because gfortran before version 8 passes it
       as int and later versions as size_t. */
    int capacity = (int)l;
    int len = (gcpm_lib_path != NULL) ? (int)strlen(gcpm_lib_path) : 0;
    int i;
    if (len > capacity) len = capacity;
    lp[0] = len;
    if (len > 0) memcpy(libpath, gcpm_lib_path, len);
    for (i = len; i < capacity; i++) {
        libpath[i] = ' ';
    }
}

/* ------------------------------------------------------------------ */
/* Internal helpers                                                     */
/* ------------------------------------------------------------------ */

static void _convert_pos(float *x, float *y, float *z, int n,
                         float *r, float *amlt, float *alatr) {
    int i;
    float rho2;
    for (i = 0; i < n; i++) {
        rho2 = x[i]*x[i] + y[i]*y[i];
        r[i] = sqrtf(rho2 + z[i]*z[i]);
        amlt[i] = atan2f(-y[i], -x[i]) * 12.0f / (float)M_PI;
        if (amlt[i] < 0.0f) amlt[i] += 24.0f;
        alatr[i] = atanf(z[i] / sqrtf(rho2));
    }
}

/* The Fortran indexes MLT tables with amlt without bounds checks, so any
   position that is not finite or has amlt outside [0, 24] must not reach it. */
static int _valid_pos(float r, float amlt, float alatr) {
    return isfinite(r) && isfinite(amlt) && isfinite(alatr)
           && amlt >= 0.0f && amlt <= 24.0f;
}

static void _build_itime(int year, int doy, int ms, int *itime) {
    if (ms < 0) ms = 0;
    if (ms > 86399999) ms = 86399999;
    itime[0] = year * 1000 + doy;    /* yeardoy format */
    itime[1] = ms;                   /* milliseconds of day */
}

/* ------------------------------------------------------------------ */
/* SM Cartesian interface                                               */
/* ------------------------------------------------------------------ */

void GCPM_v24(float *x, float *y, float *z,
              int *year, int *doy, int *ms,
              float *kp, int n,
              float *ne, float *nH, float *nHe, float *nO,
              int verbose) {

    float *r    = (float *) malloc(sizeof(float) * n);
    float *amlt = (float *) malloc(sizeof(float) * n);
    float *alatr= (float *) malloc(sizeof(float) * n);

    _convert_pos(x, y, z, n, r, amlt, alatr);

    float tmp[4];
    int itime[2];
    int i;

    for (i = 0; i < n; i++) {
        if (verbose) {
            printf("\rCalculating %6.2f%%", ((float)(100 * (i + 1))) / n);
            fflush(stdout);
        }
        _build_itime(year[i], doy[i], ms[i], itime);

        if (_valid_pos(r[i], amlt[i], alatr[i])) {
            gcpm_v24_(itime, &r[i], &amlt[i], &alatr[i], &kp[i], tmp);
            ne[i]  = tmp[0];
            nH[i]  = tmp[1];
            nHe[i] = tmp[2];
            nO[i]  = tmp[3];
        } else {
            ne[i] = nH[i] = nHe[i] = nO[i] = NAN;
        }
    }
    if (verbose) printf("\rCalculating %6.2f%%\n", 100.0f);

    free(r);
    free(amlt);
    free(alatr);
}

/* ------------------------------------------------------------------ */
/* Native dipole interface                                              */
/* ------------------------------------------------------------------ */

void GCPM_v24_native(float *r, float *amlt, float *alatr,
                     int *year, int *doy, int *ms,
                     float *kp, int n,
                     float *ne, float *nH, float *nHe, float *nO,
                     int verbose) {

    float tmp[4];
    int itime[2];
    int i;

    for (i = 0; i < n; i++) {
        if (verbose) {
            printf("\rCalculating %6.2f%%", ((float)(100 * (i + 1))) / n);
            fflush(stdout);
        }
        _build_itime(year[i], doy[i], ms[i], itime);

        if (_valid_pos(r[i], amlt[i], alatr[i])) {
            gcpm_v24_(itime, &r[i], &amlt[i], &alatr[i], &kp[i], tmp);
            ne[i]  = tmp[0];
            nH[i]  = tmp[1];
            nHe[i] = tmp[2];
            nO[i]  = tmp[3];
        } else {
            ne[i] = nH[i] = nHe[i] = nO[i] = NAN;
        }
    }
    if (verbose) printf("\rCalculating %6.2f%%\n", 100.0f);
}
