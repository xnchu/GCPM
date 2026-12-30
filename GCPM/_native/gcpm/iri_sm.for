c
c	This subroutine is used to call the IRI model from GCPM
c
c  modified to use iri2007 on 30Oct2007 by dlg
c
c  outf(1,1) = electron density in m-3, oarr(2) = hmF2 in km. The other
c  elements of outf and oarr are not for use: which of them are set depends
c  on how the result was obtained.
c
	subroutine iri_sm(alatr,along,r,itime,outf,oarr)
c
	real alatr,along,r,outf(20,1000),oarr(100)
	integer*4 itime(2)
c
	call iri_sm_calc(.true.,alatr,along,r,itime,outf,oarr)
c
	return
	end
c
c  As iri_sm, for callers that need only hmF2 = oarr(2) or the values in
c  /irioutput/. outf(1,1) has no meaning.
c
	subroutine iri_sm_hmf2(alatr,along,r,itime,outf,oarr)
c
	real alatr,along,r,outf(20,1000),oarr(100)
	integer*4 itime(2)
c
	call iri_sm_calc(.false.,alatr,along,r,itime,outf,oarr)
c
	return
	end
c
c  Turn the shortcuts of iri_sm_calc on (ion.ne.0, the default) or off, for
c  the tests, which compare the results with and without them.
c
	subroutine iri_sm_shortcuts(ion)
c
	integer*4 ion
	logical shortcuts,forget
	common /irishort/ shortcuts,forget
c
	shortcuts=ion.ne.0
	forget=.true.
c
	return
	end
c
c  This subroutine does the work of iri_sm and iri_sm_hmf2.
c
c  IRI takes most of the time of GCPM, and GCPM needs little of what it
c  calculates. There are two shortcuts. They do not change the results.
c  1. iri_sub is asked only for hmF2 (igcpm=1) or only for the electron
c     density (igcpm=2,3), see iri-2026/irisub.for.
c  2. hmF2, NmF2 and the thickness parameter of the topside are kept for the
c     locations of recent calls. They depend on the location (geographic
c     latitude and longitude) and on time, but not on height. GCPM often
c     returns to a location, for example for the bridge at the magnetic
c     equator, which depends on MLT and time only. Values are found by the
c     bits of latitude and longitude, and only as long as the time is that
c     of the last call of iri_sub: the variables that iri_sub saves from one
c     call to the next, rz12 and f107 in /irioutput/ and iri_t1 and iri_t2
c     are then as another call would leave them.
c
	subroutine iri_sm_calc(density,alatr,along,r,itime,outf,oarr)
c
c  Updated for IRI-2026: jf(50), outf(20,1000), oarr(100)
c
	logical density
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

c  what iri_sub calculates; see there
	integer*4 igcpm
	common /gcpmsw/ igcpm
c  thickness parameter of the topside, set by iri_sub
	real b2top,tcor1,tcor2
	integer*4 itopn
	common /blo11/ b2top,itopn,tcor1,tcor2

	logical shortcuts,forget
	common /irishort/ shortcuts,forget
	data shortcuts/.true./,forget/.true./

c  Values kept for nkept locations: the bits of the geographic latitude and
c  longitude, hmF2, and, if kept is .true., NmF2 and b2top. They are valid if
c  itimeno, which numbers the times, is that of the current time.
	integer*4 nkept,itimeno,k
	parameter (nkept=4096)
	integer*4 itno(nkept),ilat(nkept),ilong(nkept),jlat,jlong
	real hmf2k(nkept),anmf2k(nkept),b2topk(nkept)
	logical kept(nkept),found
	save itimeno,itno,ilat,ilong,hmf2k,anmf2k,b2topk,kept
	data itimeno/0/,itno/nkept*-1/

	logical iri_initialized
	save iri_initialized
	data iri_initialized/.false./

	data re/6371.0/,raddeg/57.295780/
c  IRI-2026 defaults (all .true. except jf(4,5,6,23,30,33,35,39,40,47)), with
c  messages off (34), with jf(29)=.false., and with the outputs that GCPM
c  does not read switched off: temperatures (2), ion composition (3), ion
c  drift (21), spread-F probability (28), plasma bubble probability (38) and
c  sporadic-E probability (45,46). The electron density, hmF2, Rz12 and
c  F10.7 that IRI returns are the same with and without them.
c
c  jf(29) and jf(30) both .false. select the NeQuick topside, as in the GCPM
c  v2.4 distribution (its jf(29),jf(30) for IRI-2007 are .false.,.false.).
c  The IRI-2026 default, jf(29)=.true., is the IRI-cor2 topside, which IRI
c  extends into its own plasmasphere model. Its density falls much more slowly
c  with height near 400 km, where iri_ps_bridge and iri_ps_eq_bridge take the
c  slope of their power laws, and GCPM densities along field lines above the
c  ionosphere then come out up to 10**5 times too high.
	data jf/
     &    .true.,.false.,.false.,.false.,.false.,.false., ! 1-6 (2=no Te,Ti,3=no ions)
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
	igcpm=0
	if(shortcuts) then
c  look for values kept for this location
	  if(forget .or. itime(1).ne.iri_t1 .or.
     &	     itime(2).ne.iri_t2) then
	    itimeno=itimeno+1
	    forget=.false.
	  end if
	  jlat=transfer(blatd,jlat)
	  jlong=transfer(blongd,jlong)
	  k=ieor(ieor(jlat,ishft(jlat,-11)),
     &	         ieor(ishft(jlong,-2),ishft(jlong,-13)))
	  k=iand(k,nkept-1)+1
	  found=itno(k).eq.itimeno .and. ilat(k).eq.jlat .and.
     &	        ilong(k).eq.jlong
	  if(found .and. .not.density) then
	    oarr(2)=hmf2k(k)
	    return
	  end if
	  igcpm=1
	  if(density) igcpm=2
	  if(found .and. density) then
	    if(kept(k)) then
c  the topside, as in iri_sub
	      if(aheight.ge.hmf2k(k) .and. aheight.ge.80.0) then
	        ne=topq(aheight,anmf2k(k),hmf2k(k),b2topk(k))
	        if(aheight.gt.hmf2k(k) .and. ne.gt.anmf2k(k))
     &	           ne=anmf2k(k)
	        ne=amax1(0.0,ne)
	        outf(1,1)=ne
	        oarr(2)=hmf2k(k)
	        return
	      end if
	      igcpm=3
	    end if
	  end if
	end if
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

	if(igcpm.gt.0) then
	  itno(k)=itimeno
	  ilat(k)=jlat
	  ilong(k)=jlong
	  hmf2k(k)=oarr(2)
	  kept(k)=density
	  if(density) then
	    anmf2k(k)=oarr(1)
	    b2topk(k)=b2top
	  end if
	end if
c
	  rz12=oarr(33)
c	  f107=63.75+rz12*(0.728+rz12*0.00089)	!this is from iris12.for
c this is from Hathaway, March 22, 2000
c	  f107=49.4 + 0.97*rz12 + 17.6*exp(-0.035*rz12)
        f107=oarr(41)
	  ne=outf(1,1)
c  not calculated, and not used by GCPM
	  nh=outf(6,1)
	  nhe=outf(7,1)
	  no=outf(5,1)
c
	return
	end


