import sys,pickle,itertools; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4')
from rt import *
nw,mw,skw,timw=B.load(373); nb=len(skw)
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
    return u
HB={'thighR':10,'shinR':11,'thighL':13,'shinL':14,'pelvis':1}
HP={k:hull_planes(loc_verts(b)) for k,b in HB.items()}
# cloth samples (local to bone)
def samples(b):
    V=loc_verts(b); obj=skw[b][0]; S=[v for v in V]
    for prim in mw.tmd.objects[obj].prims:
        ids=prim.decode()['verts']
        for a,c in itertools.combinations(ids,2): S.append((V[a]+V[c])/2)
        S.append(V[list(ids)].mean(0))
    return np.array(S)
CL={b:samples(b) for b in (16,17,18)}
def depth(pose):
    p=[list(v) for v in pose]; p[0]=[4096,4096,4096,0,0,0,0,0,0]
    w=world(skw,p); out={}
    for b,S in CL.items():
        M=np.array(w[b])[:3]; W=S@M[:,:3].T+M[:,3]
        for k,hb in HB.items():
            Mi=np.array(w[hb]); R=Mi[:3,:3]; t=Mi[:3,3]; L=(W-t)@R   # local coords (rot orth? scale ~1)
            dd=np.full(len(L),1e9)
            for n,c in HP[k]: dd=np.minimum(dd,c-L@n)
            mx=dd.max() if True else 0
            out[(b,k)]=float(dd.max())
    return out
def report(name,frames):
    mx={}
    for f in frames:
        for k,v in depth(f).items(): mx[k]=max(mx.get(k,-1e9),v)
    print(name,{f'{b}/{k}':round(v,1) for (b,k),v in mx.items() if v>-8})
    return mx
if __name__=='__main__':
    idle=clip(mw,skw,0)[0]; report('rest',[idle])
    for nm,f in [('walk_new',pickle.load(open(sys.argv[1],'rb'))),]: report(nm,f)
