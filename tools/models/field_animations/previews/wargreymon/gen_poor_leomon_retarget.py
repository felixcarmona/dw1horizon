"""Retarget a source species' idle (slot 0) onto WarGreymon (373): world-rotation deltas per mapped bone, feet planted by 2-bone IK,
plates 16/17/18 by the same damped spring as the run work.  usage: gen_idle.py SPECIES OUT.pkl [N]"""
import sys,json,pickle; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4')
from rt import *
D=math.pi/180
def Rx(d):
    c,s=math.cos(d*D),math.sin(d*D); return [[1,0,0],[0,c,-s],[0,s,c]]
def Rz(d):
    c,s=math.cos(d*D),math.sin(d*D); return [[c,-s,0],[s,c,0],[0,0,1]]
def mv(R,v): return [sum(R[i][j]*v[j] for j in range(3)) for i in range(3)]
def sub(a,b): return [x-y for x,y in zip(a,b)]
def add(a,b): return [x+y for x,y in zip(a,b)]
def mul(a,k): return [x*k for x in a]
SP=48; SLOT=1; OUT=sys.argv[1]; NN=int(sys.argv[2]) if len(sys.argv)>2 else 0
PAR=dict(wn=0.9,zeta=0.30,kin=0.012,kroll=0.010,thighc=0.40,flapc=0.55,flap0=0.0,cycles=8,hs=1.0,ts=1.0)
if len(sys.argv)>3: PAR.update(json.loads(sys.argv[3]))
from resamp import resamp
ns,ms,sks,tims=B.load(SP)
src0=clip(ms,sks,SLOT); Nm=len(src0)-1; ref0=clip(ms,sks,0)[0]
N=NN or Nm
src=resamp(src0,Nm,N,sks)[:N]
nw,mw,skw,timw=B.load(373); nb=len(skw); mw=mmd.MMD.parse(open('/tmp/council/idle3/o/before.MMD','rb').read(),nb)
idle=clip(mw,skw,0)[0]; idle[0]=[4096,4096,4096,0,0,0,0,0,0]
Rref=wrots(skw,idle); Pref=wpos(skw,idle)[0]
Rs=[wrots(sks,f) for f in src]; Rr=wrots(sks,ref0)
def delta(t,b): return m3(Rs[t][b],m3t(Rr[b]))
def sc(R,w): return retarget.scale_rot(R,w) if w!=1 else R
# WarGreymon bone <- [(source bone, weight)]  (left = world x<0 in WarGreymon)
if SP==9:   # Meramon: arms L 10,11,12 / R 6,7,8; torso 2; head 4; pelvis 1
    MAP={2:[(2,0.5)],3:[(2,1.0)],4:[(4,0.5)],5:[(4,1.0)],6:[(10,1)],7:[(11,1)],8:[(6,1)],9:[(7,1)]}
elif SP==48: # Leomon: arms L 8,9,10 / R 5,6,7; spine 2, chest 3, head 4
    MAP={2:[(2,1.0)],3:[(3,1.0)],4:[(4,0.5)],5:[(4,1.0)],6:[(8,1)],7:[(9,1)],8:[(5,1)],9:[(6,1)]}
HR=(Pref[1][1]-0)  # pelvis height ref
ratio=PAR['hs']*(-idle[1][7])/(-ref0[1][7])
class Poser:
    def __init__(s,pose,prev): s.pose=pose; s.prev=prev; s.W={}
    def wr(s,b):
        if b not in s.W:
            par=skw[b][1]; Rl=mmd.rot_matrix(*s.pose[b][3:6]); s.W[b]=m3(s.wr(par),Rl) if par>=0 else Rl
        return s.W[b]
    def set(s,b,Rt):
        par=skw[b][1]; loc=m3(m3t(s.wr(par)),Rt)
        e=mmd.matrix_euler(loc,s.prev.get(b,idle[b][3:6])); s.prev[b]=e; s.pose[b][3:6]=list(e); s.W.clear()

import numpy as np
def paxis(m,sk,pose,b,down=True):
    p=[list(v) for v in pose]; p[0]=[4096,4096,4096,0,0,0,0,0,0]
    V=np.array(verts_w(m,sk,p,b)); c=V.mean(0); u,s_,vt=np.linalg.svd(V-c); a=vt[0]
    if a[1]<0: a=-a
    return [float(x) for x in a]
def unit(v): n=math.sqrt(sum(x*x for x in v)); return [x/n for x in v]
def segdir(sk,pose,a,b):
    P=wpos(sk,pose)[0]; return unit(sub(P[b],P[a]))
# WG arm axes at rest: shoulder bone -> its child (offset), claw -> mesh axis; Leomon: upper arm 5->6, forearm 6->7 (R), 8->9, 9->10 (L)
Pi=wpos(skw,idle)[0]
AX0={6:unit(sub(Pi[7],Pi[6])),8:unit(sub(Pi[9],Pi[8])),7:paxis(mw,skw,idle,7),9:paxis(mw,skw,idle,9)}
ARM={6:(8,0),7:(9,0),8:(5,0),9:(6,0)}   # WG bone -> (source bone whose segment direction is copied)
SEG={5:(5,6),6:(6,7),8:(8,9),9:(9,10)}
LAX=[{sb:segdir(sks,f,*SEG[sb]) for sb in SEG} for f in src]
LAX0={sb:segdir(sks,ref0,*SEG[sb]) for sb in SEG}
print('AX0',{k:[round(x,2) for x in v] for k,v in AX0.items()},file=sys.stderr)
LEGS=[(10,11,12),(13,14,15)]
L1={w:math.dist([0,0,0],idle[w[1]][6:9]) for w in LEGS}; L2={w:math.dist([0,0,0],idle[w[2]][6:9]) for w in LEGS}
prev={}; frames=[]; ext=[]
for t in range(N):
    pose=[list(v) for v in idle]
    for k in range(3): pose[1][6+k]=idle[1][6+k]+ratio*PAR['ts']*(src[t][1][6+k]-ref0[1][6+k])
    pose[1][7]-=PAR.get('raise',0)
    ps=Poser(pose,prev)
    for b in (2,3,4,5):
        (sb,w),=MAP[b]
        ps.set(b,m3(sc(delta(t,sb),w),Rref[b]))
    # arms hang where the source's arm hangs in the world: swing the WG bone's rest axis (keeping its own splay in x) onto
    # the direction with the source's z and the rest x; no twist about the axis
    for b,(sb,sc_) in ARM.items():
        a0=AX0[b]; ls=LAX[t][sb]
        tx=a0[0]*PAR.get('splay',1.0); tz=a0[2]+PAR.get('armz',1.0)*(ls[2]-LAX0[sb][2])
        ty=math.sqrt(max(1e-6,1-tx*tx-tz*tz)); tg=[tx,ty,tz]
        ps.set(b,m3(retarget.swing(a0,tg),Rref[b]))
    for b in (19,20):
        ps.set(b,m3(sc(delta(t,2),PAR.get('plate',0.4)),Rref[b]))
    pos=wpos(skw,ps.pose)[0]
    for lg in LEGS:
        wh,wk,wa=lg; hip=pos[wh]; ank=[Pref[wa][0]*PAR.get('wx',1.0),Pref[wa][1],Pref[wa][2]-PAR.get('fz',0)]
        pole=sub(Pref[wk],Pref[wh])
        knee,an2=legik.solve(hip,ank,L1[lg],L2[lg],pole)
        ext.append(math.dist(hip,ank)/(L1[lg]+L2[lg]))
        ps.set(wh,m3(retarget.swing(mv(Rref[wh],idle[wk][6:9]),sub(knee,hip)),Rref[wh]))
        ps.set(wk,m3(retarget.swing(mv(Rref[wk],idle[wa][6:9]),sub(an2,knee)),Rref[wk]))
        ps.set(wa,Rref[wa]); ankpos=ank
    frames.append(ps)
def secondary(frames):
    P0=[]; R1=[]
    for t,ps in enumerate(frames):
        pos=wpos(skw,ps.pose)[0]; R1.append(ps.wr(1)); P0.append({b:pos[b] for b in (16,17,18)})
    thp={}
    for pb,th in ((17,10),(18,13)):
        l=[]
        for ps in frames:
            d_=mv(mmd.rot_matrix(*ps.pose[th][3:6]),[0,1,0]); a=math.degrees(math.atan2(-d_[2],d_[1]))
            d0=mv(mmd.rot_matrix(*idle[th][3:6]),[0,1,0]); a0=math.degrees(math.atan2(-d0[2],d0[1])); l.append(a-a0)
        thp[pb]=l
    thp[16]=[max(0.0,thp[17][t],thp[18][t]) for t in range(N)]
    res={}; w0=PAR['wn']; z=PAR['zeta']; SUB=8
    for pb in (16,17,18):
        acc=[]
        for t in range(N):
            a=sub(add(P0[(t+1)%N][pb],P0[(t-1)%N][pb]),mul(P0[t][pb],2)); acc.append(mv(m3t(R1[t]),a))
        th=ph=0.0; vth=vph=0.0
        for c in range(PAR['cycles']):
            out=[]
            for t in range(N):
                tgt=(-PAR['flapc']*thp[16][t]-PAR['flap0']) if pb==16 else -PAR['thighc']*thp[pb][t]
                ax,ay,az=acc[t]
                for _ in range(SUB):
                    dt=1.0/SUB
                    fth=-w0*w0*(th-tgt)-2*z*w0*vth-PAR['kin']*az*57.3
                    fph=-w0*w0*(ph)-2*z*w0*vph+PAR['kroll']*ax*57.3
                    vth+=fth*dt; vph+=fph*dt; th+=vth*dt; ph+=vph*dt
                out.append((th,ph))
        res[pb]=out
    for t,ps in enumerate(frames):
        for pb in (16,17,18):
            th,ph=res[pb][t]
            ps.set(pb,m3(R1[t],m3(Rz(ph),m3(Rx(th),mmd.rot_matrix(*idle[pb][3:6])))))
    return res
res=secondary(frames)
for pb in (16,17,18): print(pb,'pitch',[round(x[0],1) for x in res[pb]],'roll',[round(x[1],1) for x in res[pb]],file=sys.stderr)
fr=[f.pose for f in frames]
# planted check
dev=0
for p in fr:
    pp=wpos(skw,p)[0]
    for lg in LEGS: dev=max(dev,math.dist(pp[lg[2]],[Pref[lg[2]][0]*PAR.get('wx',1.0),Pref[lg[2]][1],Pref[lg[2]][2]-PAR.get('fz',0)]))
print('SP',SP,'N',N,'ratio',round(ratio,3),'ankle max dev',round(dev,2),'ext max',round(max(ext),3),'min',round(min(ext),3),file=sys.stderr)
fr.append([list(v) for v in fr[0]])
pickle.dump(fr,open(OUT,'wb'))
