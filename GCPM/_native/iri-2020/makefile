all:
	gfortran -w -c -fPIC -std=legacy -fno-automatic \
		irisub.for irifun.for igrf.for cira.for iridreg.for iritec.for \
		iriflip.for irirtam.for rocdrift.for

clean:
	rm -f *.o
