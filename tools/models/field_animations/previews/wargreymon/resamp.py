import sys; sys.path.insert(0,'/tmp/council/wolf3b/wolf2lib')
import mmd
from lib import *
def _q(R): return mmd.quat(*mmd.matrix_euler(R))
def resamp(fr,Nm,N,sk):
    """fr has Nm+1 frames (last = loop closure with root offset). returns N+1 frames."""
    if N==Nm: return [[list(v) for v in f] for f in fr]
    out=[]; prev=None
    for t in range(N+1):
        x=t*Nm/N; i=min(int(x),Nm-1); u=x-i; A=fr[i]; B_=fr[i+1]; f=[]
        for b in range(len(A)):
            a=A[b]; c=B_[b]; v=[a[k]+(c[k]-a[k])*u for k in range(9)]
            if b>0:
                Ra=mmd.rot_matrix(*a[3:6]); Rb=mmd.rot_matrix(*c[3:6])
                qa=_q(Ra); qb=_q(Rb)
                if sum(p*q for p,q in zip(qa,qb))<0: qb=[-q for q in qb]
                R=mmd.quat_matrix(mmd._slerp(qa,qb,u))
                e=mmd.matrix_euler(R,a[3:6]); v[3:6]=list(e)
            f.append(v)
        out.append(f)
    return out
