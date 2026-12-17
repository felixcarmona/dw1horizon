"""Feet polish (feet bones 12 and 15 only): planted ticks keep the clip's foot pitch (sole stays where it was), the
airborne foot pitch and yaw follow one smooth Hermite curve from take-off to landing (toe-off roll continues, toe lifts
into the heel strike, no jump at the lift-off), never lower than the clip's own clearance; the landing tick may ease its
heel-strike angle while the heel stays within 6 units of the floor. Ankles, shins and everything else are untouched."""
import sys,pickle,math; sys.path[:0]=['/tmp/council/wolf3b','/tmp/council/wolf4','/tmp/ww']
from feet_polish import *
FEET={'L':(11,12),'R':(14,15)}
def herm(p0,p1,m0,m1,u):
    h00=2*u**3-3*u**2+1; h10=u**3-2*u**2+u; h01=-2*u**3+3*u**2; h11=u**3-u**2
    return h00*p0+h10*m0+h01*p1+h11*m1
def runs(mask):
    n=len(mask); out=[]
    if all(mask): return [(0,n-1,True)]
    start=None
    # find a False position to start after
    i0=next(i for i in range(n) if not mask[i])
    t=0
    while t<n:
        i=(i0+t)%n
        if mask[i]:
            j=t
            while j+1<n and mask[(i0+j+1)%n]: j+=1
            out.append(((i0+t)%n,(i0+j)%n,j-t+1)); t=j+1
        else: t+=1
    return out
def polish(fr,N,S0=6.0,CL=8.0,TOL=6.0,MID=-5.0,PRE=7.0):
    out=[[list(v) for v in f] for f in fr]; info={}
    for side,(shin,fb) in FEET.items():
        Wl,V,fl,lat=prep(fr,N,fb); par=skw[fb][1]
        pit=[pitch_of(Wl[t][fb][:3,:3],fl) for t in range(N)]
        yaw=[yaw_of(Wl[t][fb][:3,:3],fl) for t in range(N)]
        low=[-lowest(Wl[t][fb][:3,:3],V,Wl[t][fb][1,3]) for t in range(N)]
        contact=[low[t]<=4.0 for t in range(N)]
        for t in range(N):
            if not contact[t] and low[t]<=9.0 and contact[(t-1)%N] and contact[(t+1)%N]: contact[t]=True
        R0=Wl[0][fb][:3,:3]; sg=1.0 if pitch_of(R0@rax(lat,5),fl)>pitch_of(R0,fl) else -1.0
        def h_at(t,th):
            return -lowest(Wl[t][fb][:3,:3]@rax(lat,sg*(th-pit[t])),V,Wl[t][fb][1,3])
        newp=list(pit); newy=list(yaw)
        for t in range(N):                    # a planted tick that hovers (a pop of a few units): put the sole back on the floor
            if contact[t] and low[t]>1.0:
                for g in np.arange(0,60.1,0.5):
                    hit=[th for th in (pit[t]+g,pit[t]-g) if -0.1<=h_at(t,th)<=1.0]
                    if hit: newp[t]=hit[0]; break
        air=[not c for c in contact]
        for (s,e,L) in runs(air):
            a=(s-1)%N; b=(e+1)%N
            ma=0.4*max(-S0,min(S0,pit[a]-pit[(a-1)%N])); mb=0.0
            ya=yaw[a]; yb=yaw[b]
            T=L+1
            um=0.45; up=(T-1.2)/T if T>4 else None
            tm=MID
            kn=[(0.0,pit[a])]+[(um,tm)]+([(up,max(pit[b],PRE))] if up and up>um+0.1 else [])+[(1.0,pit[b])]
            sl=[ma*T]
            for i in range(1,len(kn)-1):
                sl.append(0.5*((kn[i][1]-kn[i-1][1])/(kn[i][0]-kn[i-1][0])+(kn[i+1][1]-kn[i][1])/(kn[i+1][0]-kn[i][0])))
            sl.append(mb*T)
            def curve(u):
                for i in range(len(kn)-1):
                    if u<=kn[i+1][0]+1e-9:
                        w=kn[i+1][0]-kn[i][0]; v=(u-kn[i][0])/w
                        return herm(kn[i][1],kn[i+1][1],sl[i]*w,sl[i+1]*w,v)
                return kn[-1][1]
            for k in range(L):
                t=(s+k)%N; u=(k+1)/T
                newp[t]=curve(u)
                newy[t]=herm(ya,yb,0,0,u)
        # clearance: never lower than the clip's own clearance (nearest feasible pitch to the curve)
        for it in range(8):
            for t in range(N):
                if contact[t] or contact[(t-1)%N] or contact[(t+1)%N]: continue
                newp[t]=0.25*newp[(t-1)%N]+0.5*newp[t]+0.25*newp[(t+1)%N]
        for t in range(N):
            if contact[t]: continue
            need=min(low[t],CL)
            if h_at(t,newp[t])<need:
                for g in np.arange(0.5,90,0.5):
                    hit=[th for th in (newp[t]+g,newp[t]-g) if h_at(t,th)>=need]
                    if hit: newp[t]=hit[0]; break
        # landing tick(s): ease the heel-strike pitch while the heel stays within TOL of the floor
        for t in range(N):
            if not contact[t]: continue
            prv=(t-1)%N; 
            if contact[prv]: continue
            tgt=0.5*(newp[prv]+pit[(t+1)%N]) if contact[(t+1)%N] else pit[t]
            tgt=min(newp[t],max(tgt,newp[t]-40))
            best=newp[t]
            for g in np.arange(0,40.1,0.5):
                th=newp[t]-g
                if th<tgt-0.01 and g>0: break
                hh=h_at(t,th)
                if -0.3<=hh<=TOL: best=th
                else: break
            newp[t]=best
        # roll (about the foot's own forward axis): smooth in the air as well
        def roll_of(R): l=R@lat; return math.degrees(math.asin(max(-1,min(1,l[1]/np.linalg.norm(l)))))
        rol=[roll_of(Wl[t][fb][:3,:3]) for t in range(N)]; newr=list(rol)
        for (s_,e_,L_) in runs(air):
            a_=(s_-1)%N; b_=(e_+1)%N; T_=L_+1
            for k in range(L_):
                t=(s_+k)%N; newr[t]=herm(rol[a_],rol[b_],0,0,(k+1)/T_)
        sgr=1.0 if roll_of(Wl[0][fb][:3,:3]@rax(fl,5))>roll_of(Wl[0][fb][:3,:3]) else -1.0
        for t in range(N):
            R=Wl[t][fb][:3,:3]; dp=newp[t]-pit[t]; dy=newy[t]-yaw[t]; dr=newr[t]-rol[t]
            Rn=rax(np.array([0,1.0,0]),-dy)@(R@rax(lat,sg*dp))
            Rn=Rn@rax(fl,sgr*dr)
            M=Wl[t][par][:3,:3].T@Rn
            hint=fr[t-1][fb][3:6] if t>0 else fr[t][fb][3:6]
            out[t][fb][3:6]=list(mmd.matrix_euler(M.tolist(),hint))
        info[side]=(pit,newp,yaw,newy,low,contact)
    if len(out)>N: out[N]=[list(v) for v in out[0]]; out[N][0]=list(fr[N][0])
    return out,info
if __name__=='__main__':
    fr=pickle.load(open(sys.argv[1],'rb')); N=len(fr)-1; o,info=polish(fr,N,MID=float(sys.argv[3]) if len(sys.argv)>3 else -5.0)
    pickle.dump(o,open(sys.argv[2],'wb'))
    for s,(p,np_,y,ny,low,c) in info.items():
        print(s,'pitch',[round(x) for x in p]);print('  ->   ',[round(x) for x in np_]);print('  yaw ',[round(x) for x in y]);print('  ->   ',[round(x) for x in ny])
