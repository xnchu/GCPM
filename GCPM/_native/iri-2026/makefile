# The Fortran compiler; set it on the make command line to use another gfortran
# (see ../Makefile).
FC = gfortran

all:
	$(FC) -O2 -w -c -fPIC -std=legacy -fno-automatic \
		irisub.for irifun.for igrf.for cira.for iridreg.for iritec.for \
		iriflip.for rocdrift.for

clean:
	rm -f *.o
