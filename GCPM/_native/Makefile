# Makefile for GCPM v2.4 Python package native library
# Author: Xiangning Chu (chuxiangning_at_gmail.com)

UNAME := $(shell uname)
ifeq ($(UNAME), Darwin)
    SHARED_FLAGS = -dynamiclib
else
    SHARED_FLAGS = -shared
endif

# obj and lib are not files. lib depends on obj so that the link waits for the
# compile when make runs in parallel (make -j, or -j in MAKEFLAGS).
.PHONY: all obj lib clean cleanobj

all: lib

obj:
	cd iri-2020 && $(MAKE)
	cd xform && $(MAKE)
	cd gcpm && $(MAKE)
	gcc -c -fPIC gcpm_core.c -o gcpm_core.o

lib: obj
	gfortran -fPIC -fno-automatic -ffree-line-length-none --std=legacy \
	         $(SHARED_FLAGS) -lm -o gcpm_v24.so \
	         gcpm_core.o iri-2020/*.o xform/*.o gcpm/*.o

clean:
	cd iri-2020 && $(MAKE) clean
	cd xform && $(MAKE) clean
	cd gcpm && $(MAKE) clean
	rm -f gcpm_core.o gcpm_v24.so

cleanobj:
	cd iri-2020 && $(MAKE) clean
	cd xform && $(MAKE) clean
	cd gcpm && $(MAKE) clean
	rm -f gcpm_core.o
