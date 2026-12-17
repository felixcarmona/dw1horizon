import sys,json,pickle; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4')
from rt import *
D=math.pi/180
def Rx(d):
    c,s=math.cos(d*D),math.sin(d*D); return [[1,0,0],[0,c,-s],[0,s,c]]
def mv(R,v): return [sum(R[i][j]*v[j] for j in range(3)) for i in range(3)]
def sub(a,b): return [x-y for x,y in zip(a,b)]
def add(a,b): return [x+y for x,y in zip(a,b)]
def mul(a,k): return [x*k for x in a]
def unit(a): n=math.sqrt(sum(x*x for x in a)); return [x/n for x in a]
def qslerp(Ra,Rb,u):
    qa=mmd.quat(*mmd.matrix_euler(Ra)); qb=mmd.quat(*mmd.matrix_euler(Rb))
    if sum(x*y for x,y in zip(qa,qb))<0: qb=[-x for x in qb]
    return mmd.quat_matrix(mmd._slerp(qa,qb,u))
def smooth(u): u=max(0,min(1,u)); return u*u*(3-2*u)
PAR=dict(slot=2,polef=30,cE=0.9,minc=14,fs=0.45,fmax=38,toe=32,sv=0.89,dY=0.0,flap=110,flap_amp=50,shield=0.3,plate=0.35,armgain=1.0)
PAR.update(json.loads(sys.argv[1]) if len(sys.argv)>1 else {})
OUT=sys.argv[2]
nm,mm,skm,timm=B.load(66)
CFG={2:dict(ms=2,Nm=24,N=24,VW=770/48.0,legs=[([20,21,22,23,0,1,2,3,4,5,6],1),([8,9,10,11,12,13,14,15,16,17],11)]),
     3:dict(ms=3,Nm=34,N=34,VW=306/31.0,legs=[([29,30,31,32,33,0,1,2,3,4,5,6,7,8],1),([11,12,13,14,15,16,17,18,19,20,21],15)]),
     35:dict(ms=35,Nm=24,N=20,VW=590/20.0,legs=[([20,21,22,23,0,1,2,3,4,5,6],1),([8,9,10,11,12,13,14,15,16,17],11)])}
C=CFG[PAR['slot']]; Nm=C['Nm']
from resamp import resamp
run0=clip(mm,skm,C['ms'])[:Nm+1]
run=resamp(run0,Nm,C['N'],skm)[:C['N']]

nw,mw,skw,timw=B.load(373); nb=len(skw)
idle=clip(mw,skw,0)[0]
N=C['N']; VW=C['VW']; VM=-(run0[Nm][0][8]-run0[0][0][8])/N; k=VW/VM; sv=PAR['sv']
Rm=[wrots(skm,f) for f in run]; Pm=[wpos(skm,f)[0] for f in run]; Wm=[world(skm,f) for f in run]
def mpt(t,b,loc):
    M=Wm[t][b]; return [M[r][0]*loc[0]+M[r][1]*loc[1]+M[r][2]*loc[2]+M[r][3] for r in range(3)]
CM=(3,39,-40); CW=(0,32,-55); TOE=(0,32,-150); I3=[[1,0,0],[0,1,0],[0,0,1]]
def scst(st):
    if N==Nm: return list(st)
    ss=set(st); out=[]
    for t in range(N):
        tt=t*Nm/N
        if min(min(abs(tt-q),Nm-abs(tt-q)) for q in ss)<=0.5: out.append(t)
    # rotate so the block starts at its first tick
    for i in range(len(out)):
        if (out[i]-1)%N not in out: return out[i:]+out[:i]
    return out
LEGS=[dict(m=(19,20,21),w=(13,14,15),st=scst(C['legs'][0][0]),mid=round(C['legs'][0][1]*N/Nm)%N),
      dict(m=(22,23,24),w=(10,11,12),st=scst(C['legs'][1][0]),mid=round(C['legs'][1][1]*N/Nm)%N)]
print('N',N,'VW',round(VW,2),'VM',round(VM,2),[L['st'] for L in LEGS],file=sys.stderr)
mhy=sum(Pm[t][18][1] for t in range(N))/N
zrel=[Pm[t][18][2]+VM*t for t in range(N)]; mz=sum(zrel)/N
FV={b:[v[:3] for v in mw.tmd.obj_verts(skw[b][0])] for b in (12,15)}
def unw(L,t):  # unwrap tick so a stance is contiguous
    st=L['st']; return t+N if (st[0]>st[-1] and t<=st[-1]) else t
for L in LEGS:
    a=L['m'][2]
    L['raw']=[[mpt(t,a,CM)[0]-Pm[t][L['m'][0]][0], 0, k*(mpt(t,a,CM)[2]+VM*t)] for t in range(N)]
    L['Rmid']=Rm[L['mid']][a]
    L['wz']=sum(-VW*unw(L,u)+L['raw'][u][2] for u in L['st'])/len(L['st'])   # world z of planted sole centre
    L['xr']=sum(L['raw'][u][0] for u in L['st'])/len(L['st'])
def upper(t,dY):
    pose=[list(v) for v in idle]; pose[0]=[4096,4096,4096,0,0,0,0,0,-VW*t]
    pose[1][6]=idle[1][6]+Pm[t][18][0]*0.9
    pose[1][7]=idle[1][7]+sv*(Pm[t][18][1]-mhy)+dY
    pose[1][8]=idle[1][8]+k*(zrel[t]-mz)
    return pose
class Poser:
    def __init__(s,pose,prev): s.pose=pose; s.prev=prev; s.W={}
    def wr(s,b):
        if b not in s.W:
            par=skw[b][1]; Rl=mmd.rot_matrix(*s.pose[b][3:6]); s.W[b]=m3(s.wr(par),Rl) if par>=0 else Rl
        return s.W[b]
    def set(s,b,Rt):
        par=skw[b][1]; loc=m3(m3t(s.wr(par)),Rt)
        e=mmd.matrix_euler(loc,s.prev.get(b,idle[b][3:6])); s.prev[b]=e; s.pose[b][3:6]=list(e); s.W.clear()
def footlow(Rf,ank,b): return max(mv(Rf,v)[1] for v in FV[b])+ank[1]

PAR.update(dict(wn=0.9,zeta=0.30,kin=0.012,kroll=0.010,thighc=0.40,flapc=0.55,flap0=9.0,flare=0.0,cycles=6))
PAR.update(json.loads(sys.argv[1]) if len(sys.argv)>1 else {})
def Rz(d):
    c,s=math.cos(d*D),math.sin(d*D); return [[c,-s,0],[s,c,0],[0,0,1]]
def secondary(frames):
    # pivot accelerations of plate bones in bone-1 local frame (root travel removed), periodic over N ticks
    P0=[]; R1=[]
    for t,ps in enumerate(frames):
        pos=wpos(skw,ps.pose)[0]; R1.append(ps.wr(1))
        P0.append({b:add(pos[b],[0,0,VW*t]) for b in (16,17,18)})
    thp={}
    for pb,th in ((17,10),(18,13)):
        l=[]
        for ps in frames:
            d_=mv(mmd.rot_matrix(*ps.pose[th][3:6]),[0,1,0]); a=math.degrees(math.atan2(-d_[2],d_[1]))
            d0=mv(mmd.rot_matrix(*idle[th][3:6]),[0,1,0]); a0=math.degrees(math.atan2(-d0[2],d0[1])); l.append(a-a0)
        thp[pb]=l
    thp[16]=[max(0.0,thp[17][t],thp[18][t]) for t in range(N)]
    res={}
    w0=PAR['wn']; z=PAR['zeta']; SUB=8
    for pb in (16,17,18):
        acc=[]
        for t in range(N):
            a=sub(add(P0[(t+1)%N][pb],P0[(t-1)%N][pb]),mul(P0[t][pb],2)); acc.append(mv(m3t(R1[t]),a))
        th=ph=0.0; vth=vph=0.0; out=[]
        for c in range(PAR['cycles']):
            out=[]
            for t in range(N):
                if pb==16: tgt=-PAR['flapc']*thp[16][t]-PAR['flap0']
                else: tgt=-PAR['thighc']*thp[pb][t]
                ax,ay,az=acc[t]
                for _ in range(SUB):
                    dt=1.0/SUB
                    fth=-w0*w0*(th-tgt)-2*z*w0*vth-PAR['kin']*az*57.3
                    fph=-w0*w0*(ph-0.0)-2*z*w0*vph+PAR['kroll']*ax*57.3
                    vth+=fth*dt; vph+=fph*dt; th+=vth*dt; ph+=vph*dt
                out.append((th,ph))
        res[pb]=out
    for t,ps in enumerate(frames):
        for pb in (16,17,18):
            th,ph=res[pb][t]
            ps.set(pb,m3(R1[t],m3(Rz(ph),m3(Rx(th),mmd.rot_matrix(*idle[pb][3:6])))))
    secondary.res=res
def build(dY):
    prev={}; frames=[]; info={}
    # pass 1: upper body, hips, stance ankles
    for t in range(N):
        R=Rm[t]; ps=Poser(upper(t,dY),prev)
        T={1:R[18],2:R[2],3:qslerp(R[2],R[3],0.5),4:R[3],8:R[10],9:R[11],6:R[14],7:R[15]}
        for b in (1,2,3,4,6,7,8,9): ps.set(b,T[b])
        pos=wpos(skw,ps.pose)[0]
        for li,L in enumerate(LEGS):
            wh=L['w'][0]; hip=pos[wh]
            d=dict(hip=hip)
            if t in L['st']:
                i=L['st'].index(t)
                C=[hip[0]+L['xr'],0.0,L['wz']+VW*unw(L,t)-VW*t]
                ank=sub(C,mv(I3,CW)); ptoe=add(ank,TOE)
                S_=len(L['st']); fr_=max(0.0,min(1.0,(i-0.55*S_)/(0.45*S_-1))); Rf=Rx(PAR['toe']*fr_); ank=sub(ptoe,mv(Rf,TOE))
                lo=footlow(Rf,ank,L['w'][2])
                if lo>0: ank[1]-=lo
                d.update(ank=ank,Rf=Rf,st=True)
            info[(t,li)]=d
        frames.append(ps)
    # pass 2: swing ankles (polar map of Myotismon's leg + blend to the planted ends)
    ext=[]
    for t in range(N):
        R=Rm[t]; ps=frames[t]
        for li,L in enumerate(LEGS):
            d=info[(t,li)]; mh,mk,ma=L['m']; wh,wk,wa=L['w']; hip=d['hip']
            L1=math.dist([0,0,0],idle[wk][6:9]); L2=math.dist([0,0,0],idle[wa][6:9])
            def polar(tt):
                dm=sub(Pm[tt][ma],Pm[tt][mh]); em=math.sqrt(sum(x*x for x in dm))/135.0
                return mul(unit(dm),min(1.0,em*PAR['cE'])*(L1+L2))
            if not d.get('st'):
                st=L['st']; lo=st[-1]; td=st[0]
                span=(td-lo)%N; u=((t-lo)%N)/span
                elo=sub(sub(info[(lo,li)]['ank'],info[(lo,li)]['hip']),polar(lo))
                etd=sub(sub(info[(td,li)]['ank'],info[(td,li)]['hip']),polar(td))
                e=add(mul(elo,1-smooth(u)),mul(etd,smooth(u)))
                ank=add(add(hip,polar(t)),e)
                Rf=retarget.scale_rot(m3(R[ma],m3t(L['Rmid'])),PAR['fs'])
                ax_,ang_=retarget.axis_angle(Rf)
                if abs(math.degrees(ang_))>PAR['fmax']: Rf=retarget.from_axis_angle(ax_,math.copysign(PAR['fmax']*D,ang_))
                mid=(t-lo)%N>1 and (td-t)%N>1
                lw=footlow(Rf,ank,wa)
                if lw>-(PAR['minc'] if mid else 0): ank[1]-=lw+(PAR['minc'] if mid else 0)
                d.update(ank=ank,Rf=Rf)
            ank=d['ank']; Rf=d['Rf']
            hm,km,am=Pm[t][mh],Pm[t][mk],Pm[t][ma]
            un=unit(sub(am,hm)); kv=sub(km,hm); pole=add(sub(kv,mul(un,sum(x*y for x,y in zip(kv,un)))),mul(mv(ps.wr(1),[0,0,-1]),PAR['polef']))
            ext.append(round(math.dist(ank,hip)/(L1+L2),2))
            knee,an2=legik.solve(hip,ank,L1,L2,pole)
            ps.set(wh,m3(retarget.swing(mv(R[mh],idle[wk][6:9]),sub(knee,hip)),R[mh]))
            ps.set(wk,m3(retarget.swing(mv(R[mk],idle[wa][6:9]),sub(an2,knee)),R[mk]))
            ps.set(wa,Rf)
        pose=ps.pose
        cm=sum(run[q][8][3] for q in range(N))/N; dl=(run[t][8][3]-cm)*PAR['shield']*360/4096
        for b in (19,20): ps.set(b,m3(ps.wr(2),m3(Rx(dl),mmd.rot_matrix(*idle[b][3:6]))))
    secondary(frames)
    return [f.pose for f in frames],ext
fr,ext=build(PAR['dY'])
import itertools
for pb in (16,17,18): print(pb,'pitch',[round(x[0]) for x in secondary.res[pb]],'roll',[round(x[1]) for x in secondary.res[pb]],file=sys.stderr)
fr.append([list(v) for v in fr[0]]); fr[-1][0][8]=-VW*N
pickle.dump(fr,open(OUT,'wb'))

print('ext max',max(ext),'ext>1.02:',sum(1 for e in ext if e>1.02),'of',len(ext),file=sys.stderr)
print('stance ticks',[L['st'] for L in LEGS],file=sys.stderr)
