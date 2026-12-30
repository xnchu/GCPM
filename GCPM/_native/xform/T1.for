c
c	transformation matrix t1=<theta,z>
c
c	iverse = 1 straight transform
c	      =-1 inverse transform
c
	subroutine t1(itime,x_in,x_out,iverse)
c
	real theta,x_in(3),x_out(3)
	integer*4 itime(2),iverse
c
	call t1_angle(itime,theta)
c
	call rotate_z (float(iverse)*theta,x_in,x_out)
c
	return
	end
c
c	the angle theta of t1; it depends only on time
c
	subroutine t1_angle(itime,theta)
c
	real theta,t0,ut,temp
	integer*4 itime(2),iday,iyr
	parameter (degrad=3.1415927/180.0)
c
	temp=t0(itime,iyr,iday,ut)
	theta=(100.461+36000.770*temp+15.04107*ut)*degrad
c
	return
	end

