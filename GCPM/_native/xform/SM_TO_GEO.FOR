c
c	transformation from SM to GEO coordinates
c
c	itime(1)=yyyyddd		year (yyyy) and day-of-year (ddd)
c	itime(2)=msec		miliseconds of day in UT
c	coordinates x_in and x_out are Cartesian and real*4
c
	subroutine sm_to_geo (itime,x_in,x_out)
c
	real*4 x_in(3),x_out(3)
	real*4 temp1(3),temp2(3),temp3(3),temp4(3)
	real*4 mu,psi,epsilon,lamdas,theta
	real*4 c4,s4,c3,s3,c2z,s2z,c2x,s2x,c1,s1
	integer*4 itime(2),itime_o(2)
	logical first
	save itime_o,first,c4,s4,c3,s3,c2z,s2z,c2x,s2x,c1,s1
	data first/.true./
c
c	The transformation is
c	  call t4(itime,x_in,temp1,-1)
c	  call t3(itime,temp1,temp2,-1)
c	  call t2(itime,temp2,temp3,-1)
c	  call t1(itime,temp3,x_out,1)
c	The angles depend only on time, so their sines and cosines are
c	kept until the time changes. The rotations are written out below in
c	the order and form of rotate_x, rotate_y and rotate_z.
c
	if(first .or. itime(1).ne.itime_o(1) .or.
     &	   itime(2).ne.itime_o(2)) then
	  call t4_angle(itime,mu)
	  call t3_angle(itime,psi)
	  call t2_angles(itime,epsilon,lamdas)
	  call t1_angle(itime,theta)
	  c4=cos(-mu)
	  s4=sin(-mu)
	  c3=cos(-psi)
	  s3=sin(-psi)
	  c2z=cos(-lamdas)
	  s2z=sin(-lamdas)
	  c2x=cos(-epsilon)
	  s2x=sin(-epsilon)
	  c1=cos(theta)
	  s1=sin(theta)
	  itime_o(1)=itime(1)
	  itime_o(2)=itime(2)
	  first=.false.
	end if
c
c	t4: rotate_y(-mu)
	temp1(1)=x_in(1)*c4+x_in(3)*s4
	temp1(2)=x_in(2)
	temp1(3)=x_in(3)*c4-x_in(1)*s4
c	t3: rotate_x(-psi)
	temp2(1)=temp1(1)
	temp2(2)=temp1(2)*c3+temp1(3)*s3
	temp2(3)=temp1(3)*c3-temp1(2)*s3
c	t2: rotate_z(-lamdas), rotate_x(-epsilon)
	temp3(1)=temp2(1)*c2z+temp2(2)*s2z
	temp3(2)=temp2(2)*c2z-temp2(1)*s2z
	temp3(3)=temp2(3)
	temp4(1)=temp3(1)
	temp4(2)=temp3(2)*c2x+temp3(3)*s2x
	temp4(3)=temp3(3)*c2x-temp3(2)*s2x
c	t1: rotate_z(theta)
	x_out(1)=temp4(1)*c1+temp4(2)*s1
	x_out(2)=temp4(2)*c1-temp4(1)*s1
	x_out(3)=temp4(3)
c
	return
	end

