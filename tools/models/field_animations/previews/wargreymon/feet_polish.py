"""Feet polish: only the foot bones (12 left, 15 right) change. Per foot and tick the foot pitch (about its own lateral
axis, around the ankle) and, in the air, its yaw are re-chosen as the smoothest cyclic path that keeps the sole where the
clip put it: planted ticks stay on the floor (lowest sole point 0..tol), airborne ticks never go lower than the clip's
own clearance. Ankles, shins and everything else are untouched (the foot's world rotation is the only thing rewritten)."""
import sys,pickle,math; sys.path[:0]=['/tmp/council/wolf3b','/tmp/council/wolf4','/tmp/ww']
from rt import *
import numpy as np
D=math.pi/180
nw,mw,skw,timw=B.load(373)
def neutral(p): p=[list(v) for v in p]; p[0]=[4096,4096,4096,0,0,0,0,0,0]; return p
def Ws(pose): return [np.array(x) for x in world(skw,neutral(pose))]
def rax(n,d):
    n=n/np.linalg.norm(n); K=np.array([[0,-n[2],n[1]],[n[2],0,-n[0]],[-n[1],n[0],0]]); t=d*D
    return np.eye(3)+math.sin(t)*K+(1-math.cos(t))*K@K
FEET={'L':(11,12),'R':(14,15)}
def prep(fr,N,fb):
    Wl=[Ws(fr[t]) for t in range(N)]
    V=np.array([[x,y,z] for x,y,z,_ in mw.tmd.obj_verts(skw[fb][0])],float)
    tm=max(range(N),key=lambda t:Wl[t][fb][1,3])      # y is down: the lowest-standing ankle
    fl=Wl[tm][fb][:3,:3].T@np.array([0,0,-1.0])
    lat=Wl[tm][fb][:3,:3].T@np.array([1.0,0,0])
    return Wl,V,fl,lat
def pitch_of(R,fl):
    f=R@fl; return math.degrees(math.asin(-f[1]/np.linalg.norm(f)))
def yaw_of(R,fl):
    f=R@fl; return math.degrees(math.atan2(f[0],-f[2]))
def lowest(R,V,o): return (R@V.T).T[:,1].max()+o     # y down: larger = lower
def smooth_path(cands,feas,orig,lam,cyc=True,wd=1.0):
    """cands: per tick array of candidate values; feas: per tick boolean mask; returns smoothest cyclic choice"""
    n=len(cands); reps=3; T=n*reps
    INF=1e18
    cost=None; back=[]
    for k in range(T):
        i=k%n; c=cands[i]; ok=feas[i]; own=lam*(c-orig[i])**2+np.where(ok,0,INF)
        if cost is None: cost=own; back.append(None); continue
        pc=cands[(k-1)%n]
        M=cost[:,None]+wd*(c[None,:]-pc[:,None])**2
        b=M.argmin(0); cost=M.min(0)+own; back.append(b)
    j=int(cost.argmin()); path=[0]*T
    for k in range(T-1,-1,-1):
        path[k]=j
        if back[k] is not None: j=int(back[k][j])
    mid=range(n,2*n)
    return [cands[k%n][path[k]] for k in mid]
def polish(fr,N,verbose=''):
    out=[[list(v) for v in f] for f in fr]
    info={}
    for side,(shin,fb) in FEET.items():
        Wl,V,fl,lat=prep(fr,N,fb)
        par=skw[fb][1]
        pit=[pitch_of(Wl[t][fb][:3,:3],fl) for t in range(N)]
        yaw=[yaw_of(Wl[t][fb][:3,:3],fl) for t in range(N)]
        low=[-lowest(Wl[t][fb][:3,:3],V,Wl[t][fb][1,3]) for t in range(N)]   # height above floor (y=0)
        contact=[low[t]<=1.5 for t in range(N)]
        # sign: does Rot(lat,+d) raise the pitch?
        R0=Wl[0][fb][:3,:3]; sg=1.0 if pitch_of(R0@rax(lat,5),fl)>pitch_of(R0,fl) else -1.0
        grid=np.arange(-70,70.01,0.5)
        # --- pitch
        cands=[];feas=[];orig=[]
        for t in range(N):
            R=Wl[t][fb][:3,:3]; o=Wl[t][fb][1,3]; p0=pit[t]
            ps=np.array([p0+g for g in grid]); h=np.array([-lowest(R@rax(lat,sg*g),V,o) for g in grid])
            near_step=max(abs(pit[t]-pit[(t-1)%N]),abs(pit[(t+1)%N]-pit[t]))
            if contact[t]:
                tol=1.5 if near_step<8 else 6.0
                ok=(h>=-0.3)&(h<=tol)
            else:
                ok=h>=min(low[t],6.0)-0.01
            cands.append(ps); feas.append(ok); orig.append(p0)
        newp=smooth_path(cands,feas,orig,lam=0.02)
        # --- yaw: only in the air (planted yaw stays)
        yc=[];yf=[];yo=[]
        for t in range(N):
            ys=np.array([yaw[t]+g for g in np.arange(-20,20.01,0.5)])
            ok=np.abs(ys-yaw[t])<0.01 if contact[t] else np.ones(len(ys),bool)
            yc.append(ys);yf.append(ok);yo.append(yaw[t])
        newy=smooth_path(yc,yf,yo,lam=0.3)
        for t in range(N):
            R=Wl[t][fb][:3,:3]; dp=newp[t]-pit[t]; dy=newy[t]-yaw[t]
            Rn=rax(np.array([0,1.0,0]),-dy)@(R@rax(lat,sg*dp)) if False else rax(np.array([0,1.0,0]),dy)@(R@rax(lat,sg*dp))
            M=Wl[t][par][:3,:3].T@Rn
            hint=fr[t-1][fb][3:6] if t>0 else fr[t][fb][3:6]
            out[t][fb][3:6]=list(mmd.matrix_euler(M.tolist(),hint))
        info[side]=(pit,newp,yaw,newy,low,contact)
    if len(out)>N: out[N]=[list(v) for v in out[0]]; out[N][0]=list(fr[N][0])
    return out,info
if __name__=='__main__':
    fr=pickle.load(open(sys.argv[1],'rb')); N=len(fr)-1; o,info=polish(fr,N)
    pickle.dump(o,open(sys.argv[2],'wb'))
    for s,(p,np_,y,ny,low,c) in info.items(): print(s,'pitch',[round(x) for x in p],'->',[round(x) for x in np_])
