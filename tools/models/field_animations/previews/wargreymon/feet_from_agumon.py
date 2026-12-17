"""Feet from Agumon (WarGreymon foot bones 12 and 15 only): per state (tired walk = slot 3, walk = slot 2, run = slot 4)
Agumon's own clip gives the foot pitch curve of each leg (foot bones 17 and 21, world pitch about the lateral axis, flat
plant = 0). Four landmarks per cycle (first and last flat-planted tick, deepest toe-down, highest toe-up/heel strike) are
found in Agumon's curve; WarGreymon's matching landmarks come from its own planted ticks (the planted run) and the same
fractions of its swing; the curve is resampled between landmarks (piecewise-linear time warp, loop closed) and added to
WarGreymon's own flat pitch. Only where the sole would cross the floor the pitch is limited (nearest feasible angle).
Usage: feet_from_agumon.py OUTDIR  (reads *_shin_polish.pkl next to this file; scratch libs as the other previews)."""
import sys,os,pickle,math; sys.path[:0]=['/tmp/council/wolf3b','/tmp/council/wolf4','/tmp/ww']
HERE=os.path.dirname(os.path.abspath(__file__))
from rt import *
import numpy as np
D=math.pi/180
na,ma,ska,tima=B.load(3); nw,mw,skw,timw=B.load(373)
SLOT={'tired_walk':3,'walk':2,'run':4}
LEGS=[(12,21),(15,17)]          # WarGreymon foot bone <- Agumon foot bone (x side matches)
def neutral(p): p=[list(v) for v in p]; p[0]=[4096,4096,4096,0,0,0,0,0,0]; return p
def Ws(sk,pose): return [np.array(x) for x in world(sk,neutral(pose))]
def rax(n,d):
    n=n/np.linalg.norm(n); K=np.array([[0,-n[2],n[1]],[n[2],0,-n[0]],[-n[1],n[0],0]]); t=d*D
    return np.eye(3)+math.sin(t)*K+(1-math.cos(t))*K@K
def verts(m,sk,fb): return np.array([[x,y,z] for x,y,z,_ in m.tmd.obj_verts(sk[fb][0])],float)
def curve(m,sk,fr,N,fb):
    """pitch (deg, toe up positive, forward = mesh centroid direction), lowest-point height, local forward, wl list"""
    V=verts(m,sk,fb); fl=V.mean(0); fl/=np.linalg.norm(fl)
    Wl=[Ws(sk,fr[t]) for t in range(N)]; pit=[];low=[]
    for t in range(N):
        R=Wl[t][fb][:3,:3]; f=R@fl; pit.append(math.degrees(math.asin(-f[1]/np.linalg.norm(f))))
        low.append(-((R@V.T).T[:,1].max()+Wl[t][fb][1,3]))
    return np.array(pit),np.array(low),fl,Wl,V
def cyc_runs(mask):
    n=len(mask)
    if all(mask): return [(0,n-1)]
    i0=next(i for i in range(n) if not mask[i]); out=[]; t=0
    while t<n:
        i=(i0+t)%n
        if mask[i]:
            j=t
            while j+1<n and mask[(i0+j+1)%n]: j+=1
            out.append(((i0+t)%n,(i0+j)%n)); t=j+1
        else: t+=1
    return out
def rlen(a,b,n): return (b-a)%n+1
def agumon_flat():
    """Agumon's flat-plant pitch: the most common pitch (2 deg bins) of his foot over every state and leg while the sole is on the floor"""
    vals=[]
    for slot in SLOT.values():
        fr=clip(ma,ska,slot); N=len(fr)-1
        for fa in (17,21):
            p,l,_,_,_=curve(ma,ska,fr,N,fa); vals+= [p[t] for t in range(N) if -3.0<=l[t]<=2.0 and abs(p[(t+1)%N]-p[t])<3 and abs(p[t]-p[(t-1)%N])<3]
    h,e=np.histogram(vals,bins=np.arange(-90,91,2.0)); k=int(h.argmax()); return float(np.mean([v for v in vals if e[k]<=v<e[k+1]]))
FLAT_A=None
def agumon_planted(m,sk,fr,N,fb):
    """planted ticks of Agumon's foot: ankle world z (root included) moves less than 55 % of the root's own step"""
    z=[Ws(sk,fr[t])[fb][2,3]+fr[t][0][8] for t in range(N+1)]
    pl=[abs(z[t+1]-z[t])<=0.55*max(abs(fr[t+1][0][8]-fr[t][0][8]),1e-6) for t in range(N)]
    for t in range(N):                       # one-tick gaps inside a stance
        if not pl[t] and pl[(t-1)%N] and pl[(t+1)%N]: pl[t]=True
    return pl
def landmarks_agumon(p,pl):
    global FLAT_A
    n=len(p)
    if FLAT_A is None: FLAT_A=agumon_flat()
    runs=cyc_runs(pl); a,b=max(runs,key=lambda r:rlen(r[0],r[1],n))
    sw=[(b+1+k)%n for k in range(n-rlen(a,b,n))]
    c=min(sw,key=lambda i:p[i]); d=max(sw,key=lambda i:p[i])
    return FLAT_A,a,b,c,d
def planted_mask(low,thr=4.0):
    n=len(low); pl=[low[i]<=thr for i in range(n)]
    for t in range(n):
        if not pl[t] and low[t]<=10.0 and pl[(t-1)%n] and pl[(t+1)%n]: pl[t]=True
    return pl
def planted_run(low,thr=4.0):
    n=len(low); runs=cyc_runs(planted_mask(low,thr))
    return max(runs,key=lambda r:rlen(r[0],r[1],n))
def warp_positions(N,Na,wa,ag):
    """WarGreymon tick t -> float tick of Agumon's curve. wa/ag = (a,b,c,d) landmark ticks (cyclic order a<=b<c<d<a) """
    def unwrap(lm,n):
        out=[lm[0]]
        for v in lm[1:]: out.append(out[-1]+((v-out[-1])%n))
        out.append(out[0]+n); return out
    # c,d fractions inside the swing for WarGreymon follow Agumon's
    a,b,c,d=ag; swa=(a-b)%Na or Na
    fc=((c-b)%Na)/swa; fd=((d-b)%Na)/swa
    wa_a,wa_b=wa; swl=(wa_a-wa_b)%N or N
    wc=wa_b+fc*swl; wd=wa_b+fd*swl
    wl=[wa_a,wa_b,wc,wd]; wl=[wa_a, wa_a+((wa_b-wa_a)%N), wa_a+((wa_b-wa_a)%N)+fc*swl, wa_a+((wa_b-wa_a)%N)+fd*swl, wa_a+N]
    al=[a, a+((b-a)%Na), a+((b-a)%Na)+fc*swa, a+((b-a)%Na)+fd*swa, a+Na]
    pos=[]
    for t in range(N):
        tt=wl[0]+((t-wl[0])%N)
        for i in range(4):
            if tt<=wl[i+1]+1e-9:
                u=(tt-wl[i])/max(wl[i+1]-wl[i],1e-9); pos.append((al[i]+u*(al[i+1]-al[i]))%Na); break
    return pos
def interp(p,x):
    n=len(p); i=int(math.floor(x))%n; u=x-math.floor(x); return p[i]*(1-u)+p[(i+1)%n]*u
def retarget(state,frames_w,N,fr_a,Na,info):
    out=[[list(v) for v in f] for f in frames_w]
    for fb,fa in LEGS:
        pa,la,fla,_,_=curve(ma,ska,fr_a,Na,fa)
        flat_a,a,b,c,d=landmarks_agumon(list(pa),agumon_planted(ma,ska,fr_a,Na,fa))
        pw,lw,flw,Wl,V=curve(mw,skw,frames_w,N,fb)
        st=[pw[t] for t in range(N) if lw[t]<=1.5 and abs(pw[(t+1)%N]-pw[t])<1 and abs(pw[t]-pw[(t-1)%N])<1]
        flat_w=float(np.median(st)) if st else float(np.median(pw))
        par=skw[fb][1]; par_lat=Wl[0][fb][:3,:3].T@np.array([1.0,0,0])
        tm=max(range(N),key=lambda t:Wl[t][fb][1,3]); lat=Wl[tm][fb][:3,:3].T@np.array([1.0,0,0])
        R0=Wl[0][fb][:3,:3]
        def pit_of(R): f=R@flw; return math.degrees(math.asin(-f[1]/np.linalg.norm(f)))
        sg=1.0 if pit_of(R0@rax(lat,5))>pit_of(R0) else -1.0
        planted=planted_mask(list(lw))
        def h_at(t,th): return -(((Wl[t][fb][:3,:3]@rax(lat,sg*(th-pw[t])))@V.T).T[:,1].max()+Wl[t][fb][1,3])
        # the flat-footed run: planted ticks where the sole lies on the floor at the flat pitch (heel strike and toe-off ticks are outside)
        pm=planted_mask(list(lw)); hf=[h_at(t,flat_w) for t in range(N)]
        ff=[pm[t] and -0.5<=hf[t]<=3.0 for t in range(N)]
        runs=cyc_runs(ff); pa0,pb0=max(runs,key=lambda r:rlen(r[0],r[1],N))
        pos=warp_positions(N,Na,(pa0,pb0),(a,b,c,d))
        tgt=[flat_w+(interp(list(pa),x)-flat_a) for x in pos]
        newp=[]
        for t in range(N):
            th=tgt[t]; toward=1.0 if flat_w>th else -1.0
            if planted[t]: up=max(3.0,lw[t]+0.5); ok=lambda x:-0.1<=h_at(t,x)<=up    # planted: sole on the floor, not through it
            else:
                need=min(lw[t],8.0); ok=lambda x:h_at(t,x)>=need   # airborne: never lower than the clip's own clearance
            if not ok(th):
                for g in np.arange(0.5,70,0.5):
                    hit=[x for x in (th+toward*g,th-toward*g) if ok(x)] if planted[t] else [x for x in (th+toward*g,) if ok(x)]
                    if hit: th=hit[0]; break
                else: th=pw[t]       # nothing near: keep the clip's own pitch
            newp.append(th)
        for t in range(N):
            R=Wl[t][fb][:3,:3]; Rn=R@rax(lat,sg*(newp[t]-pw[t])); M=Wl[t][par][:3,:3].T@Rn
            hint=frames_w[t-1][fb][3:6] if t>0 else frames_w[t][fb][3:6]
            out[t][fb][3:6]=list(mmd.matrix_euler(M.tolist(),hint))
        info[(state,fb)]=dict(flat_a=flat_a,flat_w=flat_w,ag_lm=(a,b,c,d),wg_planted=(pa0,pb0),tgt=tgt,new=newp,old=list(pw),pos=pos,low_old=list(lw),
                              agp=list(pa),lowfn=h_at,pw=pw,planted=planted)
    if len(out)>N: out[N]=[list(v) for v in out[0]]; out[N][0]=list(frames_w[N][0])
    return out
def corr(x,y): x=np.array(x)-np.mean(x); y=np.array(y)-np.mean(y); return float(x@y/math.sqrt((x@x)*(y@y)))
if __name__=='__main__':
    od=sys.argv[1]; os.makedirs(od,exist_ok=True)
    for state,slot in SLOT.items():
        fw=pickle.load(open(os.path.join(HERE,state+'_shin_polish.pkl'),'rb')); N=len(fw)-1
        fa=clip(ma,ska,slot); Na=len(fa)-1
        info={}; o=retarget(state,fw,N,fa,Na,info)
        pickle.dump(o,open(os.path.join(od,state+'_feet_agumon.pkl'),'wb'))
        for fb,fas in LEGS:
            i=info[(state,fb)]; ag=np.array(i['agp'])-i['flat_a']
            def best_uniform(x):   # Agumon resampled uniformly to N ticks at the best cyclic shift
                r=[interp(list(ag),k*Na/N) for k in range(N)]
                return max(corr(x,np.roll(r,s)) for s in range(N))
            old=np.array(i['old'])-i['flat_w']; new=np.array(i['new'])-i['flat_w']
            wr=[interp(list(ag),x) for x in i['pos']]
            print(state,'bone',fb,'AG landmarks a,b,c,d',i['ag_lm'],'flat',round(i['flat_a'],1),'WG planted',i['wg_planted'],'flat',round(i['flat_w'],1))
            print('   corr vs Agumon (landmark-warped): before %.2f  after %.2f | vs Agumon (uniform, best shift): before %.2f after %.2f'%(corr(old,wr),corr(new,wr),best_uniform(old),best_uniform(new)))
            print('   pitch before',[round(x) for x in i['old']]); print('   pitch after ',[round(x) for x in i['new']])
