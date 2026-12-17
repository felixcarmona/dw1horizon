"""Shin polish: re-solve thigh+shin (hinge knee) so the ankle and foot stay where they are but the shin plate faces
along the leg (no twist), using 4 unknowns per leg (hip pitch/yaw/roll, knee flex)."""
import sys,pickle,math; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4')
from rt import *
import numpy as np
nw,mw,skw,timw=B.load(373)
D=math.pi/180
def Rx(d): c,s=math.cos(d*D),math.sin(d*D); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def Ry(d): c,s=math.cos(d*D),math.sin(d*D); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def Rz(d): c,s=math.cos(d*D),math.sin(d*D); return np.array([[c,-s,0],[s,c,0],[0,0,1]])
def neutral(p): p=[list(v) for v in p]; p[0]=[4096,4096,4096,0,0,0,0,0,0]; return p
def W(pose): w=world(skw,neutral(pose)); return [np.array(m) for m in w]
rest=clip(mw,skw,0)[0]; WR=W(rest)
LEGS={'L':(10,11,12),'R':(13,14,15)}
REL={}
for s,(th,sh,ft) in LEGS.items():
    Rt0=WR[th][:3,:3]; Rs0=WR[sh][:3,:3]; H0=WR[th][:3,3]; K0=WR[sh][:3,3]; A0=WR[ft][:3,3]
    REL[s]=dict(Qf=Rt0.T@WR[ft][:3,:3],Q=Rt0.T@Rs0, o11=Rt0.T@(K0-H0), o12=Rs0.T@(A0-K0), P0=WR[1][:3,:3].T@Rt0)
def rot_axis(n,d):
    n=n/np.linalg.norm(n); K=np.array([[0,-n[2],n[1]],[n[2],0,-n[0]],[-n[1],n[0],0]]); t=d*D
    return np.eye(3)+math.sin(t)*K+(1-math.cos(t))*K@K
def rot_between(a,b):
    a=a/np.linalg.norm(a); b=b/np.linalg.norm(b); v=np.cross(a,b); c=a@b
    if np.linalg.norm(v)<1e-9: return np.eye(3)
    ang=math.degrees(math.atan2(np.linalg.norm(v),c)); return rot_axis(v,ang)
WF=0.5   # weight of the foot's lateral axis (rest: the pelvis's) in the knee hinge axis
CTX={}
def fk(s,R1,H,th_):
    p,y,c,a=th_; r=REL[s]
    Rref=R1@r['P0']; Rm=rot_between(Rref[:,0],CTX['n'])
    Rbase=Rm@Rref
    Rt=R1@Ry(y)@Rz(c)@R1.T@rot_axis(CTX['n'],p)@Rbase; K=H+Rt@r['o11']; Rs=Rt@Rx(a)@r['Q']; A=K+Rs@r['o12']
    return Rt,Rs,K,A
def Ex(p,y,c): return Rx(p)@Ry(y)@Rz(c)
def solve(s,R1,H,At,Kc,guess=None,muy=0.25):
    best=None
    starts=[(p,a) for p in range(-100,61,20) for a in range(-20,171,25)] if guess is None else [(guess[0],guess[3])]
    for p0,a0 in starts:
        th_=np.array([p0,0,0,a0],float); lam=1.0
        def cost(t):
            Rt,Rs,K,A=fk(s,R1,H,t); r=A-At
            return r@r+muy*(t[1]**2+t[2]**2)+0.02*((K-Kc)@(K-Kc)),r
        cur,_=cost(th_)
        for it in range(60):
            g=np.zeros(4); J=np.zeros((8,4)); 
            def res(t):
                Rt,Rs,K,A=fk(s,R1,H,t); return np.concatenate([A-At,math.sqrt(muy)*np.array([t[1],t[2]]),math.sqrt(0.02)*(K-Kc)])
            r0=res(th_)
            for j in range(4):
                d=np.zeros(4); d[j]=0.5; J[:,j]=(res(th_+d)-r0)/0.5
            while True:
                try: st=np.linalg.solve(J.T@J+lam*np.eye(4),-J.T@r0)
                except Exception: st=np.zeros(4)
                new=th_+st; r1=res(new)
                if r1@r1<r0@r0: th_=new; lam=max(lam/3,1e-3); break
                lam*=4
                if lam>1e6: break
            if lam>1e6 or np.abs(st).max()<1e-3: break
        r=res(th_); c=r@r
        if best is None or c<best[0]: best=(c,th_.copy())
    return best[1]
def fix(frames,N=None,verbose=False):
    fr=[[list(v) for v in f] for f in frames]; n=len(fr) if N is None else N
    prev={}
    out_err=[]
    for t in range(n):
        w=W(fr[t]); R1=w[1][:3,:3]
        for s,(th,sh,ft) in LEGS.items():
            H=w[th][:3,3]; At=w[ft][:3,3]; Kc=w[sh][:3,3]; Rf=w[ft][:3,:3]
            ax=At-H; ax/=np.linalg.norm(ax); xp=(R1@REL[s]['P0'])[:,0]; xf=(Rf@REL[s]['Qf'].T)[:,0]
            nn=(1-WF)*xp+WF*xf*np.sign(xf@xp); nn=nn-ax*(nn@ax); CTX['n']=nn/np.linalg.norm(nn)
            th_=solve(s,R1,H,At,Kc,guess=prev.get(s))
            Rt,Rs,K,A=fk(s,R1,H,th_); prev[s]=th_
            out_err.append(np.linalg.norm(A-At))
            for b,M in ((th,R1.T@Rt),(sh,Rt.T@Rs),(ft,Rs.T@Rf)):
                hint=fr[t-1][b][3:6] if t>0 else fr[t][b][3:6]
                fr[t][b][3:6]=list(mmd.matrix_euler(M.tolist(),hint))
    if N is not None and len(fr)>N: fr[N]=[list(v) for v in fr[0]]; fr[N][0]=list(frames[N][0])
    if verbose: print('ankle error mean/max',np.mean(out_err).round(1),np.max(out_err).round(1))
    return fr
if __name__=='__main__':
    fr=pickle.load(open(sys.argv[1],'rb')); N=int(sys.argv[3]); out=fix(fr,N,True); pickle.dump(out,open(sys.argv[2],'wb'))
