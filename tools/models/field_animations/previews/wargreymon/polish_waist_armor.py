"""Waist-armor polish: push the loincloth (16) and side plates (17, 18) out of the legs and pelvis, smoothly.
Works on a closed loop of poses (list of per-bone [sx,sy,sz,rx,ry,rz,tx,ty,tz]); only bones 16/17/18 rotations change.
Uses the build library of the council scratch (rt.py)."""
import sys,itertools,math,pickle; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4')
from rt import *
nw,mw,skw,timw=B.load(373)
def loc_verts(b): return np.array([v[:3] for v in mw.tmd.obj_verts(skw[b][0])],float)
def hull_planes(P):
    pl=[]
    for i,j,k in itertools.combinations(range(len(P)),3):
        n=np.cross(P[j]-P[i],P[k]-P[i]); l=np.linalg.norm(n)
        if l<1e-6: continue
        n/=l; d=P@n-P[i]@n
        if (d<=1e-6).all(): pl.append((n,n@P[i]))
        elif (d>=-1e-6).all(): pl.append((-n,-n@P[i]))
    u=[]
    for n,c in pl:
        if not any(np.allclose(n,m,atol=1e-4) and abs(c-e)<1e-3 for m,e in u): u.append((n,c))
    return np.array([n for n,c in u]),np.array([c for n,c in u])
HB={'thighR':10,'shinR':11,'thighL':13,'shinL':14,'pelvis':1}
HP={k:hull_planes(loc_verts(b)) for k,b in HB.items()}
def samples(b):
    V=loc_verts(b); S=[v for v in V]
    for prim in mw.tmd.objects[skw[b][0]].prims:
        ids=list(prim.decode()['verts'])
        for a,c in itertools.combinations(ids,2): S.append((V[a]+V[c])/2)
        S.append(V[ids].mean(0))
    return np.array(S)
CL={b:samples(b) for b in (16,17,18)}
D=math.pi/180
def Rx(d): c,s=math.cos(d*D),math.sin(d*D); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def Rz(d): c,s=math.cos(d*D),math.sin(d*D); return np.array([[c,-s,0],[s,c,0],[0,0,1]])
def neutral(p): p=[list(v) for v in p]; p[0]=[4096,4096,4096,0,0,0,0,0,0]; return p
def hullstate(pose):
    w=world(skw,neutral(pose)); st={}
    for k,b in HB.items():
        M=np.array(w[b]); st[k]=(M[:3,:3],M[:3,3])
    M1=np.array(w[1]); return st,M1[:3,:3]
def depth_batch(S,Rw,pos,hs,skip=()):
    """Rw (K,3,3) candidate world rotations of the cloth bone, pos (3,) -> (K,5) depth (>0 inside) per hull."""
    W=np.einsum('kij,sj->ksi',Rw,S)+pos
    out=[]
    for k in HB:
        if k in skip: out.append(np.full(len(Rw),-99.0)); continue
        R,t=hs[k]; n,c=HP[k]; L=(W-t)@R
        dd=(c[None,None,:]-L@n.T).min(axis=2)   # (K,Ns)
        out.append(dd.max(axis=1))
    return np.stack(out,axis=1)
HK=list(HB)
def cloth_world(pose,b):
    w=world(skw,neutral(pose)); M=np.array(w[b]); return M[:3,3]
def rest_depth():
    idle=clip(mw,skw,0)[0]; hs,R1=hullstate(idle); r={}
    for b in CL:
        Rw=np.array([ [ [*row] for row in m3(R1.tolist(),mmd.rot_matrix(*idle[b][3:6])) ] ])
        r[b]=depth_batch(CL[b],Rw,cloth_world(idle,b),hs)[0]
    return r
REST=rest_depth()
def series(frames,b,N):
    """(th,ph) of bone b relative to R1 and rest: loc = Rz(ph)Rx(th)*rest."""
    idle=clip(mw,skw,0)[0]; out=[]
    rr=np.array(mmd.rot_matrix(*idle[b][3:6]))
    for t in range(N):
        loc=np.array(mmd.rot_matrix(*frames[t][b][3:6]))@np.linalg.inv(rr)   # = Rz Rx
        # Rz(ph)Rx(th): matrix [[c,-s*cx? ...]]; extract
        ph=math.degrees(math.atan2(-loc[0,1],loc[1,1])) if abs(loc[2,1])<0.999 else 0
        th=math.degrees(math.atan2(-loc[2,1],loc[2,2]))
        out.append((th,ph))
    return np.array(out)
def metrics(frames,N,label=''):
    mx={}
    for t in range(N):
        hs,R1=hullstate(frames[t])
        for b in CL:
            Rw=np.array([m3(R1.tolist(),mmd.rot_matrix(*frames[t][b][3:6]))])
            d=depth_batch(CL[b],Rw,cloth_world(frames[t],b),hs)[0]
            for k,v in zip(HK,d): mx[(b,k)]=max(mx.get((b,k),-1e9),v)
    return mx
def excess(mx):
    """worst depth beyond max(rest, -1.0), per bone"""
    r={}
    for (b,k),v in mx.items(): r[b]=max(r.get(b,-1e9),v-max(REST[b][HK.index(k)],TOL[HK.index(k)]))
    return r
def smooth_circ(x,sig):
    n=len(x); k=int(math.ceil(3*sig)); w=np.array([math.exp(-0.5*(i/sig)**2) for i in range(-k,k+1)]); w/=w.sum()
    return np.array([sum(w[j]*x[(i+j-k)%n] for j in range(2*k+1)) for i in range(n)])
GR=np.arange(-40,40.1,2.5)
TOL=np.array([2.0,2.0,2.0,2.0,2.0])  # hull order: thighR shinR thighL shinL pelvis (model units, hulls are generous)
TAGAX=np.array([0,1,-0.01]); CAP=38.0  # CAP: tag swing from hanging, degrees, soft (leg clearance wins)
def solve_bone(frames,N,b,margin,lam=2.0,gam=0.02):
    """Viterbi over (dth,dph) grid per tick, circular by unrolling 3 loops; returns offsets (N,2)."""
    cand=[(a,c) for a in (GR if b!=16 else np.arange(-75,75.1,2.5)) for c in (GR if b!=16 else np.arange(-20,20.1,2.5))]; K=len(cand)
    Rd=np.array([Rz(c)@Rx(a) for a,c in cand])
    costs=[];
    for t in range(N):
        hs,R1=hullstate(frames[t]); loc=np.array(mmd.rot_matrix(*frames[t][b][3:6]))
        Rw=np.einsum('kij,jl->kil',Rd,R1@loc)     # offset applied in R1 frame: Rz Rx R1 loc ... see apply()
        Rw=np.einsum('ij,kjl->kil',R1,np.einsum('kij,jl->kil',Rd,loc))
        d=depth_batch(CL[b],Rw,cloth_world(frames[t],b),hs)
        tg=np.array([max(REST[b][i],TOL[i])-margin for i in range(len(HK))])
        viol=np.maximum(0,d-tg[None,:]).max(axis=1)
        c=gam*np.array([a*a+(c_*c_ if b!=16 else 25*c_*c_) for a,c_ in cand])+1e4*viol
        if b==16 and CAP is not None:
            v=Rw@TAGAX; sw=180-np.degrees(np.arctan2(-v[:,2],-v[:,1])); c=c+2e3*np.maximum(0,sw-CAP)
        costs.append(c)
    costs=np.array(costs)
    A=np.array(cand)
    T=np.sum((A[:,None,:]-A[None,:,:])**2,axis=2)*lam   # transition
    C3=np.concatenate([costs]*3); n=len(C3)
    V=np.zeros((n,K)); P=np.zeros((n,K),int); V[0]=C3[0]
    for i in range(1,n):
        M=V[i-1][:,None]+T; P[i]=M.argmin(axis=0); V[i]=M.min(axis=0)+C3[i]
    s=int(V[-1].argmin()); path=[s]
    for i in range(n-1,0,-1): s=P[i][s]; path.append(s)
    path=path[::-1][N:2*N]
    return A[path]
def apply(frames,N,b,off):
    for t in range(N):
        hs,R1=hullstate(frames[t]); loc=np.array(mmd.rot_matrix(*frames[t][b][3:6]))
        new=Rz(off[t][1])@Rx(off[t][0])@loc
        e=mmd.matrix_euler(new.tolist(),frames[t][b][3:6]); frames[t][b][3:6]=list(e)
def presmooth(fr,N,sig):
    for b in (16,17,18):
        s=series(fr,b,N); off=np.stack([smooth_circ(s[:,0],sig)-s[:,0],smooth_circ(s[:,1],sig)-s[:,1]],axis=1); apply(fr,N,b,off)
def polish(frames,N,sig=1.2,pre=0.0,verbose=True):
    """frames: closed loop (len N or N+1). returns new frames (copy)."""
    fr=[[list(v) for v in f] for f in frames]
    if pre>0: presmooth(fr,N,pre)
    for b in (16,17,18):
        for margin in (0,1,2,3):
            f2=[[list(v) for v in f] for f in fr]
            off=solve_bone(fr,N,b,margin)
            off=np.stack([smooth_circ(off[:,0],sig),smooth_circ(off[:,1],sig)],axis=1)
            apply(f2,N,b,off)
            ex=excess(metrics(f2,N)).get(b,0)
            if b==16 and CAP is not None and ex>0.3 and margin==3: pass
            if verbose: print('bone',b,'margin',margin,'excess',round(ex,2),'off th',round(off[:,0].min(),1),round(off[:,0].max(),1),'ph',round(off[:,1].min(),1),round(off[:,1].max(),1),file=sys.stderr)
            if ex<=0.3: break
        fr=f2
    if len(frames)>N: fr[N]=[list(v) for v in fr[0]]; fr[N][0]=list(frames[N][0])
    return fr
def smoothness(frames,N):
    r={}
    for b in (16,17,18):
        s=series(frames,b,N); d1=np.abs(np.diff(np.concatenate([s,s[:1]]),axis=0)).max(axis=0)
        d2=np.abs(np.roll(s,1,axis=0)+np.roll(s,-1,axis=0)-2*s).max(axis=0)
        r[b]=(np.round(d1,1).tolist(),np.round(d2,1).tolist(),np.round(s.min(axis=0),1).tolist(),np.round(s.max(axis=0),1).tolist())
    return r

def chest_pitch(frames,N):
    out=[]
    for t in range(N):
        w=world(skw,neutral(frames[t])); v=np.array(w[2])[:3,:3]@np.array([0,1,0.])
        out.append(math.degrees(math.atan2(-v[2],v[1])))
    return np.array(out)
def breathe(frames,N,lag=2,gains=(0.22,0.10,0.10)):
    """idle: the cloth sways a little against the chest's breathing, a couple of ticks late (nothing else moves it)."""
    cp=chest_pitch(frames,N); dev=cp-cp.mean()
    for b,g in zip((16,17,18),gains):
        off=np.array([[-g*dev[(t-lag)%N],0.0] for t in range(N)])
        apply(frames,N,b,off)
    return dev

if __name__=='__main__':
    # usage: polish_waist_armor.py IN.pkl OUT.pkl N [breathe] [CAP]   CAP = most the loincloth tag may swing forward from hanging (deg, soft; default 38)
    fr=pickle.load(open(sys.argv[1],'rb')); N=int(sys.argv[3]); CAP=float(sys.argv[5]) if len(sys.argv)>5 else 38.0
    if len(sys.argv)>4 and sys.argv[4]=='breathe': breathe(fr,N)
    out=polish(fr,N); pickle.dump(out,open(sys.argv[2],'wb'))
    print({k:round(float(v),1) for k,v in excess(metrics(out,N)).items()},smoothness(out,N))
