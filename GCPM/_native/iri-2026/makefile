# The Fortran compiler; set it on the make command line to use another gfortran
# (see ../Makefile).
FC = gfortran

GFORTRAN_FLAGS = -O2 -w -c -fPIC -std=legacy -fno-automatic -ffp-contract=off
SOURCES = irisub.for irifun.for igrf.for cira.for iridreg.for iritec.for \
          iriflip.for rocdrift.for

.PHONY: all avx2 clean

all:
	$(FC) $(GFORTRAN_FLAGS) $(SOURCES)

# The same with AVX2_FLAGS added, which ../Makefile sets. The object files go to avx2/.
avx2:
	mkdir -p avx2
	cd avx2 && $(FC) $(GFORTRAN_FLAGS) $(AVX2_FLAGS) $(addprefix ../, $(SOURCES))

clean:
	rm -f *.o
	rm -rf avx2
