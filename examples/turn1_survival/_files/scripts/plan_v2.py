"""Turn 1 survival shot list. t0 = replay seconds. Output timing is set later in edit.py from the voice."""
import numpy as np, line as L
from lib import world
def tp(s,side,extra=0,h=0):
    """track point at s; side=+1 right edge, -1 left edge, 0 centre line; extra m beyond the edge; h m above"""
    i=int(np.argmin(abs(L.S-s))); p=L.POS[i].copy()
    if side: p=p+L.RT[i]*side*((L.SR[i] if side>0 else L.SL[i])+extra)
    p[1]+=h; return [round(float(x),2) for x in p]
def drone(car,**p): return dict(car=car,shot_type="drone_follow",params=p)
def pod(car,pos,**p): return dict(car=car,shot_type="tripod",params=dict(place="world",position=pos,**p))
def orbit(car,**p): return dict(car=car,shot_type="orbit",params=p)
def heli(car,pos,look,fov): return dict(car=car,**world(pos,look,fov))
HIGH=dict(offset=[0,9,-16],aimOffset=[0,0,8],fov=55,heading="yaw",headingLag=.5)
CHASE=dict(offset=[0,3.2,-9],aimOffset=[0,0,4],fov=55,heading="travel",headingLag=.3)
# (id, car, t0, dur, shot)
Q=[
 ("s01_grid",   18, 57.6, 3.2, pod(18,tp(215,-1,5,6),fov=34,lookSmoothing=.15)),
 ("m1_tangle",  30, 71.2, 1.5, pod(30,tp(615,-1,22,5),zoom="lock",frameHeight=11,maxFov=50,lookSmoothing=.08)),
 ("m2_spin9",    9, 75.1, 1.7, drone(9,offset=[0,4,-10],aimOffset=[0,0,0],fov=55,heading="world")),
 ("m3_lap8",    27, 1050.6,1.5, pod(27,tp(720,-1,10,5),fov=36,lookSmoothing=.08)),
 ("m4_spin16",  16, 75.0, 1.4, pod(16,tp(660,1,5,4),zoom="lock",frameHeight=12,maxFov=50,lookSmoothing=.08)),
 ("m5_lap8b",   17, 1054.4,1.5, drone(17,offset=[4,6,-12],aimOffset=[0,0,0],fov=55,heading="world")),
 ("m6_3_17",     3, 77.0, 1.5, pod(3,tp(660,-1,12,6),fov=36,lookSmoothing=.08)),
 ("s02_bunch",  15, 66.2, 4.4, heli(15,tp(560,-1,25,45),tp(430,0,0,0),48)),
 ("s03_stat",   13, 60.2, 8.4, drone(13,offset=[0,14,-30],aimOffset=[0,0,25],fov=50,heading="yaw",headingLag=.6)),
 ("s04_title",  18, 309.4,7.6, pod(18,tp(560,-1,18,6),fov=42,lookSmoothing=.12)),
 ("s05_weave",  15, 59.4,11.2, dict(car=15,shot_type="keyframe_path",params=dict(space="car",heading="yaw",interp="spline",ease="smooth",keys=[dict(t=0,pos=[0,14,-22],fov=50),dict(t=5,pos=[-7,5,-12],fov=52),dict(t=11.5,pos=[-3.5,1.6,-8],fov=56)]))),
 ("s06_hold",   13, 73.6, 5.6, orbit(13,radius=11,height=4,angle=210,rate=12,fov=50,heading="yaw")),
 ("s07a_follow",15, 187.4,5.0, drone(15,offset=[-2.2,0.8,-6],aimOffset=[0,0.3,1.5],fov=48,heading="yaw",headingLag=.25)),
 ("s07b_dive",  15, 192.4,5.0, drone(15,offset=[0,8,-14],aimOffset=[0,0,6],fov=55,heading="yaw",headingLag=.5)),
 ("s07c_off",   15, 197.4,4.9, drone(15,offset=[0,26,-3],aimOffset=[0,0,0],fov=44,heading="world",positionSmoothing=.6)),
 ("s08a_tow",   26, 227.6,4.4, drone(26,offset=[3.4,1.0,-4.5],aimOffset=[0,0.3,1.5],fov=52,heading="yaw",headingLag=.3)),
 ("s08b_pass",  26, 232.0,4.3, drone(26,offset=[1.5,1.8,13],aimOffset=[0,0,-6],fov=48,heading="yaw",headingLag=.3)),
 ("s09a_speed", 14, 63.2, 4.6, drone(14,offset=[2.8,0.9,7.5],aimOffset=[0,0.3,-1],fov=52,heading="yaw",headingLag=.3)),
 ("s09b_hit",   14, 67.8, 4.0, drone(14,offset=[-0.36,1.02,-0.35],aimOffset=[-0.36,0.95,12],fov=62,heading="yaw",headingLag=0,positionSmoothing=0)),
 ("s09c_again", 23, 69.8, 3.6, pod(23,tp(545,1,5,3),fov=38,lookSmoothing=.1)),
 ("s10_clean",  18, 65.6, 7.2, drone(18,offset=[-2,4,14],aimOffset=[0,0,-3],fov=52,heading="yaw",headingLag=.4)),
 ("s11_wide",   12, 69.4, 9.0, drone(12,offset=[-14,18,-6],aimOffset=[0,0,4],fov=50,heading="world",positionSmoothing=.5)),
 ("s12_gap",    27, 70.0, 8.5, drone(27,offset=[0,32,-4],aimOffset=[0,0,6],fov=46,heading="yaw",headingLag=.8)),
 ("s13_hold",    0, 68.8, 7.8, orbit(0,radius=13,height=7,angle=150,rate=-9,fov=52,heading="yaw")),
 ("s14_end",    10, 1672.6,9.0, orbit(10,radius=8,height=1.6,angle=160,rate=-10,fov=55)),
]
S={k:dict(shot,id=k,t0=round(t,3),t1=round(t+d,3)) for k,car,t,d,shot in Q}
