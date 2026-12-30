# The Fortran compiler; set it on the make command line to use another gfortran
# (see ../Makefile).
FC = gfortran

all:
	$(FC) -O2 -w -c -fPIC -fno-automatic *.for
	$(FC) -O2 -w -c -fPIC -fno-automatic *.FOR

clean:
	rm -f *.o
