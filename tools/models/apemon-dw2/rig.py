import os, sys; sys.path[:0]=['tools/models','tools']
import preview as P, mmd, json,glob, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
sk=json.load(open(HERE+'/species.json'))['model']['skeleton']
m=mmd.MMD.parse(open('build/ape-dw2/Apemon.MMD','rb').read(),len(sk))
B=P.Build('build/council',None); t=B.find('Apemon'); _,om,osk,_t=B.load(t)
def world(mm,s,pose):
    W=[None]*len(s)
    def get(b):
        if W[b] is None:
            v=pose[b]; R=mmd.rot_matrix(*v[3:6])
            L=np.eye(4); L[:3,:3]=np.array(R,float)*np.array(v[:3])/4096; 
            if isinstance(R[0][0],int) or abs(R[0][0])>2: L[:3,:3]/=4096
            L[:3,3]=v[6:9]; W[b]=get(s[b][1])@L if s[b][1]>=0 else L
        return W[b]
    return [get(b) for b in range(len(s))]
def pose_of(mm,s,slot,k=0):
    p=[list(v) for v in mmd.simulate(mm.anims.anims[mm.anims.table[slot]],len(s))[0][k]]; p[0]=[4096]*3+[0]*6; return p
