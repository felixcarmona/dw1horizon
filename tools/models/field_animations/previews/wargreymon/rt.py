import sys,math,copy; sys.path.insert(0,'/tmp/council/wolf3b/wolf2lib')
from lib import *
import retarget, legik
W='.'  # repo checkout root
import os; os.chdir(W)
B=P.Build('build/council','extracted')
def wpos(sk,pose):
    w=world(sk,pose); return [[w[b][i][3] for i in range(3)] for b in range(len(sk))], w
def wrot_full(sk,pose):
    return wrots(sk,pose)  # excludes root scale, includes pose[0] rot
def delta(Ra,Rb):  # Ra * Rb^T
    return m3(Ra,m3t(Rb))
def eul_deg(R):
    # decompose R = Ry(yaw)*Rx(pitch)*Rz(roll) approx -> report pitch(x), yaw(y), roll(z)
    pitch=math.degrees(math.asin(max(-1,min(1,-R[1][2]))))
    yaw=math.degrees(math.atan2(R[0][2],R[2][2])); roll=math.degrees(math.atan2(R[1][0],R[1][1]))
    return pitch,yaw,roll
def foot_low(m,sk,pose,b):
    w=world(sk,pose); M=w[b]; best=None
    for x,y,z,_ in m.tmd.obj_verts(sk[b][0]):
        p=[M[r][0]*x+M[r][1]*y+M[r][2]*z+M[r][3] for r in range(3)]
        if best is None or p[1]>best[1]: best=p
    return best
def verts_w(m,sk,pose,b):
    w=world(sk,pose); M=w[b]
    return [[M[r][0]*x+M[r][1]*y+M[r][2]*z+M[r][3] for r in range(3)] for x,y,z,_ in m.tmd.obj_verts(sk[b][0])]
