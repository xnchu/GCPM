# Makefile for GCPM v2.4 Python package native library
# Author: Xiangning Chu (chuxiangning_at_gmail.com)

# Compilers. To use others, set them on the make command line:
#     make FC=gfortran-14 CC=gcc-14
# FC must be a gfortran, because the flags are gfortran's (tested with 7.5, 12.5
# and 14.3). CC and FC in the environment are not used: on many systems they
# name other compilers (module environments set FC=ifx, for example).
CC = gcc
FC = gfortran

UNAME := $(shell uname)
ifeq ($(UNAME), Darwin)
    SHARED_FLAGS = -dynamiclib
else
    SHARED_FLAGS = -shared
endif

# Fused multiply-add rounds once where separate operations round twice. Disable
# contraction in both builds, including in each Fortran makefile, since even
# the baseline compiler may target a CPU with FMA by default.
GCC_FLAGS = -O2 -c -fPIC -ffp-contract=off

# On x86-64 the same sources are compiled a second time with AVX2 instructions,
# into gcpm_v24_avx2.so. _loader.py uses it on CPUs that have them. Before
# version 12, gfortran vectorises at -O2 only with -ftree-vectorize. At -O3
# there is little extra speed, and gfortran can replace scalar sin, cos and
# pow with the vector versions of glibc (libmvec), which may round differently.
AVX2_FLAGS = -mavx2 -ftree-vectorize
# For the Fortran only: with -nostdinc gfortran (10 and later) does not read the
# glibc file that declares the vector versions, so no loop of this library calls
# them, whatever the version of gfortran decides to vectorise.
AVX2_FFLAGS = $(AVX2_FLAGS) -nostdinc
ifeq ($(shell uname -m), x86_64)
    LIBRARIES = lib lib_avx2
else
    LIBRARIES = lib
endif

# These targets are not files. lib depends on obj so that the link waits for the
# compile when make runs in parallel (make -j, or -j in MAKEFLAGS), and lib_avx2
# on obj_avx2. The object files for AVX2 have their own names and directories
# (avx2/ next to the sources), so the two builds can run at the same time.
.PHONY: all obj obj_avx2 lib lib_avx2 clean cleanobj

all: $(LIBRARIES)

obj:
	cd iri-2026 && $(MAKE)
	cd xform && $(MAKE)
	cd gcpm && $(MAKE)
	$(CC) $(GCC_FLAGS) gcpm_core.c -o gcpm_core.o

lib: obj
	$(FC) -fPIC -fno-automatic -ffree-line-length-none --std=legacy \
	         $(SHARED_FLAGS) -lm -o gcpm_v24.so \
	         gcpm_core.o iri-2026/*.o xform/*.o gcpm/*.o

obj_avx2:
	cd iri-2026 && $(MAKE) avx2 AVX2_FLAGS="$(AVX2_FFLAGS)"
	cd xform && $(MAKE) avx2 AVX2_FLAGS="$(AVX2_FFLAGS)"
	cd gcpm && $(MAKE) avx2 AVX2_FLAGS="$(AVX2_FFLAGS)"
	$(CC) $(GCC_FLAGS) $(AVX2_FLAGS) gcpm_core.c -o gcpm_core_avx2.o

lib_avx2: obj_avx2
	$(FC) -fPIC -fno-automatic -ffree-line-length-none --std=legacy \
	         $(SHARED_FLAGS) -lm -o gcpm_v24_avx2.so \
	         gcpm_core_avx2.o iri-2026/avx2/*.o xform/avx2/*.o gcpm/avx2/*.o

clean:
	cd iri-2026 && $(MAKE) clean
	cd xform && $(MAKE) clean
	cd gcpm && $(MAKE) clean
	rm -f gcpm_core.o gcpm_core_avx2.o gcpm_v24.so gcpm_v24_avx2.so

cleanobj:
	cd iri-2026 && $(MAKE) clean
	cd xform && $(MAKE) clean
	cd gcpm && $(MAKE) clean
	rm -f gcpm_core.o gcpm_core_avx2.o
