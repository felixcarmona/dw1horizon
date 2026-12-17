import sys,pickle,math; sys.path[:0]=['/tmp/ww']
from feet_polish import *
PK='./tools/models/field_animations/previews/wargreymon/'  # repo checkout root
def geo(A,Bm):
    M=A.T@Bm; return math.degrees(math.acos(max(-1,min(1,(np.trace(M)-1)/2))))
def metrics(fr,N,label):
    res={}
    for side,(shin,fb) in FEET.items() if False else (('L',(11,12)),('R',(14,15))):
        Wl,V,fl,lat=prep(fr,N,fb)
        pit=[pitch_of(Wl[t][fb][:3,:3],fl) for t in range(N)]
        low=[-lowest(Wl[t][fb][:3,:3],V,Wl[t][fb][1,3]) for t in range(N)]
        step=[geo(Wl[t][fb][:3,:3],Wl[(t+1)%N][fb][:3,:3]) for t in range(N)]
        pst=[abs(pit[(t+1)%N]-pit[t]) for t in range(N)]
        contact=[low[t]<=1.5 for t in range(N)]
        # planting: the lowest vertex of a planted foot stays put while the same vertex is lowest (pivot slide per tick)
        lowid=[];lz=[];lx=[]
        for t in range(N):
            wv=(Wl[t][fb][:3,:3]@V.T).T+Wl[t][fb][:3,3]; i=int(wv[:,1].argmax()); lowid.append(i); lz.append(wv[i,2]+fr[t][0][8]); lx.append(wv[i,0])
        slip=[]
        for t in range(N):
            u=(t+1)%N
            if contact[t] and contact[u] and lowid[t]==lowid[u] and not (t==N-1): slip.append(abs(lz[u]-lz[t]))
        # whole-sole slide over flat-footed ticks (|pitch|<3): ankle z + root
        az=[Wl[t][fb][2,3]+fr[t][0][8] for t in range(N)]
        flat=[t for t in range(N) if contact[t] and abs(pit[t])<3]
        fs=[abs(az[flat[i+1]]-az[flat[i]]) for i in range(len(flat)-1) if flat[i+1]==flat[i]+1]
        slides=dict(pivot_slip_max=round(max(slip or [0]),1),pivot_slip_sum=round(sum(slip),1),flat_ankle_move_max=round(max(fs or [0]),1))
        res[side]=dict(max_pitch_step=round(max(pst),1),max_world_step=round(max(step),1),mean_world_step=round(sum(step)/N,1),
            min_low=round(min(low),1),min_air_clear=round(min([low[t] for t in range(N) if not contact[t]] or [0]),1),slides=slides,
            airborne_ankle_jump=round(max(np.linalg.norm(np.array([Wl[(t+1)%N][fb][:3,3]])-np.array([Wl[t][fb][:3,3]])) for t in range(N)),1))
    return res
if __name__=='__main__':
    for n in ('tired_walk','walk','run'):
        for tag,f in (('before',PK+n+'_shin_polish.pkl'),('after','/tmp/ww/ft/'+n+'_feet.pkl')):
            fr=pickle.load(open(f,'rb')); N=len(fr)-1
            r=metrics(fr,N,tag); print(n,tag,N)
            for s,d in r.items(): print('  ',s,d)
    # non-foot bones identical?
    for n in ('tired_walk','walk','run'):
        a=pickle.load(open(PK+n+'_shin_polish.pkl','rb')); b=pickle.load(open('/tmp/ww/ft/'+n+'_feet.pkl','rb'))
        diff=[(t,bi) for t in range(len(a)) for bi in range(21) if a[t][bi]!=b[t][bi] and bi not in (12,15)]
        print(n,'other-bone diffs',len(diff),'frames',len(a),len(b),'closing==first rot:',all(abs(b[-1][bi][k]-b[0][bi][k])<1e-6 for bi in (12,15) for k in range(3,6)))
