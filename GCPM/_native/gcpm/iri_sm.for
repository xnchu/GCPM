c
c	This subroutine is used to call the IRI model from GCPM
c
c  modified to use iri2007 on 30Oct2007 by dlg
c
	subroutine iri_sm(alatr,along,r,itime,outf,oarr)
c
c  Updated for IRI-2026: jf(50), outf(20,1000), oarr(100)
c
	real alatr,along,outf(20,1000),oarr(100)
	real dhour,r,aheight,blongd,ne,nh,nhe,no
	real delh,re,rz12,f107,raddeg
	real pos_sm(3),pos_geo(3),blatr,blatd,blong,rtemp
	integer*4 ddd,jmag,itime(2),yyyy,i
	logical jf(50)

	common /irioutput/ rz12,f107,ne,nh,nhe,no

c  Time of the last real IRI evaluation, i.e. the time that rz12 and f107 in
c  /irioutput/ belong to. Read by ne_inner_ps to detect stale values.
	integer*4 iri_t1,iri_t2
	common /iritime/ iri_t1,iri_t2
	data iri_t1/-99/,iri_t2/-99/

	logical iri_initialized
	save iri_initialized
	data iri_initialized/.false./

	data re/6371.0/,raddeg/57.295780/
c  IRI-2026 defaults (all .true. except jf(4,5,6,23,30,33,35,39,40,47)), with
c  messages off (34), with jf(29)=.false., and with four outputs that GCPM
c  does not read switched off: ion drift (21), spread-F probability (28),
c  plasma bubble probability (38) and sporadic-E probability (45,46). The
c  electron density, hmF2, Rz12 and F10.7 that IRI returns are the same with
c  and without them; without the spread-F probability a call of IRI takes
c  about a third less time.
c
c  jf(29) and jf(30) both .false. select the NeQuick topside, as in the GCPM
c  v2.4 distribution (its jf(29),jf(30) for IRI-2007 are .false.,.false.).
c  The IRI-2026 default, jf(29)=.true., is the IRI-cor2 topside, which IRI
c  extends into its own plasmasphere model. Its density falls much more slowly
c  with height near 400 km, where iri_ps_bridge and iri_ps_eq_bridge take the
c  slope of their power laws, and GCPM densities along field lines above the
c  ionosphere then come out up to 10**5 times too high.
	data jf/
     &    .true.,.true.,.true.,.false.,.false.,.false.,  ! 1-6
     &    .true.,.true.,.true.,.true.,.true.,.true.,     ! 7-12
     &    .true.,.true.,.true.,.true.,.true.,.true.,     ! 13-18
     &    .true.,.true.,.false.,.true.,.false.,.true.,   ! 19-24 (21=no drift,23=f)
     &    .true.,.true.,.true.,.false.,.false.,.false.,  ! 25-30 (28=no spread-F,29=f,30=f NeQuick)
     &    .true.,.true.,.false.,.false.,.false.,.true.,  ! 31-36 (33=f,34=f no msgs,35=f)
     &    .true.,.false.,.false.,.false.,.true.,.true.,  ! 37-42 (38=no bubbles,39=f,40=f)
     &    .true.,.true.,.false.,.false.,.false.,.true.,  ! 43-48 (45,46=no Es prob.,47=f)
     &    .true.,.true./                                 ! 49-50
	data delh/1.0/
c
c  Load IRI-2026 index files into common blocks on first call
	if(.not.iri_initialized) then
	  call read_ig_rz
	  call readapf107
	  iri_initialized=.true.
	end if

	yyyy=itime(1)/1000
	ddd=itime(1)-yyyy*1000
	dhour=float(itime(2))/3600000.0+25.0
c
	aheight=(r-1.0)*re
c	  print*,'iri_sm:',aheight,alatr,along,r,itime
	if(aheight.gt.3000.0) then
	  outf(1,1)=0.0
	  oarr(2)=0.0
	  return
	end if

c
	call pol_to_cart(alatr,along,r,pos_sm)
	call sm_to_geo(itime,pos_sm,pos_geo)
	call cart_to_pol(pos_geo,blatr,blong,rtemp)
	blatd=blatr*raddeg
	blongd=blong*raddeg
c
	jmag=0
c	  print*,'iri called with:'
c	  print*,blatd,blongd,yyyy,-ddd,dhour,aheight
	call iri_sub(jf,jmag,blatd,blongd,yyyy,-ddd,dhour,
     &		aheight,aheight,delh,outf,oarr)
c  record which time the /irioutput/ values set below are for
	  iri_t1=itime(1)
	  iri_t2=itime(2)
c	  print*,'density returned=',outf(1,1),oarr(2)
	  outf(1,1)=amax1(0.0,outf(1,1))

	  rz12=oarr(33)
c	  f107=63.75+rz12*(0.728+rz12*0.00089)	!this is from iris12.for
c this is from Hathaway, March 22, 2000
c	  f107=49.4 + 0.97*rz12 + 17.6*exp(-0.035*rz12)
        f107=oarr(41)
	  ne=outf(1,1)
	  nh=outf(6,1)
	  nhe=outf(7,1)
	  no=outf(5,1)
c
	return
	end


