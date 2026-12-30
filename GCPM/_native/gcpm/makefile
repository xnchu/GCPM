# The Fortran compiler; set it on the make command line to use another gfortran
# (see ../Makefile).
FC = gfortran

all:
	$(FC) -O2 -w -c -fPIC -fno-automatic -fd-lines-as-comments \
		--std=legacy *.for

clean:
	rm -f *.o
