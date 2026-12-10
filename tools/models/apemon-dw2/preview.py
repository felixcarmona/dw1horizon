import os, sys
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'rig.py')).read())
import animsheet, subprocess, os
sys.path.insert(0, os.getcwd())
from tools.image import Image, ImageDraw, ImageFont
tim=mmd.Tim4(open('build/ape-dw2/Apemon.TIM','rb').read()); _,_,_,otim=B.load(t) if False else (0,0,0,None)
CH={3:4,4:5,6:7,7:8,10:11,11:12,13:14,14:15}
def verts(mm,s,b,M): return np.array([v[:3] for v in mm.tmd.obj_verts(s[b][0])],float)@M[:3,:3].T+M[:3,3]
def seg(mm,s,W,b):
    end = W[CH[b]][:3,3] if b in CH else verts(mm,s,b,W[b]).mean(0)
    v=end-W[b][:3,3]; return v/(np.linalg.norm(v) or 1)
def rot_of(M): u,_,vt=np.linalg.svd(M[:3,:3]); return u@vt
def align(a,b):
    v=np.cross(a,b); c=float(a@b)
    K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+K+K@K/(1+c)
ci=world(om,osk,pose_of(om,osk,0)); pi=pose_of(m,sk,0); di=world(m,sk,pi)
LIMB=[3,4,5,6,7,8,10,11,12,13,14,15]
A={b: align(seg(m,sk,di,b),seg(om,osk,ci,b)) if 3<=b<=8 else np.eye(3) for b in range(1,16)}
def low(mm,s,W): return max(verts(mm,s,b,W[b])[:,1].max() for b in range(len(s)) if s[b][0]>=0)
def adapted(cw):
    R={b: rot_of(cw[b])@rot_of(ci[b]).T@A[b]@rot_of(di[b]) for b in range(1,16)}
    W=[None]*16; W[0]=np.eye(4)
    def get(b):
        if W[b] is None:
            M=np.eye(4); M[:3,:3]=R[b]; par=sk[b][1]
            if par>0:
                P_=get(par); M[:3,3]=P_[:3,3]+P_[:3,:3]@np.array(pi[b][6:9],float)
            else:
                M[:3,3]=di[9][:3,3]+(cw[9][:3,3]-ci[9][:3,3])-R[1]@np.array(pi[9][6:9],float)
            W[b]=M
        return W[b]
    for b in range(1,16): get(b)
    dy=low(om,osk,cw)-low(m,sk,W)
    for b in range(1,16): W[b][1,3]+=dy
    return W
CS=np.array([v[:3] for v in om.tmd.obj_verts(osk[16][0])],float)
DS=np.array([v[:3] for v in m.tmd.obj_verts(sk[1][0])],float)[:24]
import itertools
def axes(X): u,_,vt=np.linalg.svd(X-X.mean(0)); return vt.T
Va,Vb=axes(DS),axes(CS); best=None
for sg in itertools.product((1,-1),repeat=3):
    R_=Vb@np.diag(sg)@Va.T
    if np.linalg.det(R_)<0: continue
    X=(DS-DS.mean(0))@R_.T+CS.mean(0); D_=np.linalg.norm(X[:,None]-CS[None],axis=2); e=D_.min(1).mean()+D_.min(0).mean()
    if best is None or e<best[0]: best=(e,X)
SL=best[1]; print('staff fit',best[0])
def staffpos(k,cw,W):
    held=SL@cw[16][:3,:3].T+cw[16][:3,3]+(verts(m,sk,5,W[5]).mean(0)-verts(om,osk,5,cw[5]).mean(0))
    u=min(1,max(0,(k-4)/10)); u=u*u*(3-2*u)
    return (1-u)*verts(m,sk,1,W[1])[:24]+u*held
def tris(mm,s,W,sc,staff=None):
    out=[]
    for b,(oi,_) in enumerate(s):
        if oi<0: continue
        V=verts(mm,s,b,W[b])
        if staff is not None and b==1: V=V.copy(); V[:24]=staff
        V=V*sc
        for p in mm.tmd.objects[oi].prims:
            d=p.decode(); i=d['verts']
            for c in [(0,1,2)]+([(1,3,2)] if len(i)==4 else []):
                out.append(([list(V[i[k]]) for k in c],[d['uv'][k] for k in c] if d['uv'] else None,d))
    return out
cur_tim=B.load(t)[3]
print(type(cur_tim))
es=P.engine_scale(t); sc=es*P.height_of(P.posed(om,osk)[0])/P.height_of(P.posed(m,sk)[0])
AV=A; AI={b: np.eye(3) for b in range(1,16)}
AL={b: align(seg(m,sk,di,b),seg(om,osk,ci,b)) if b>=10 else np.eye(3) for b in range(1,16)}
AB={b: align(seg(m,sk,di,b),seg(om,osk,ci,b)) if b>=3 and b!=9 else np.eye(3) for b in range(1,16)}
W_=520; font=ImageFont.load_default(size=26)
ff=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W_*2}x{W_}','-r','20','-i','-','-c:v','libx264','-pix_fmt','yuv420p','-crf','27',sys.argv[1]],stdin=subprocess.PIPE)
sheet=[]
names=json.load(open(HERE+'/species.json'))['techniques']
CLIPS=[(0,'Idle'),(2,'Walk'),(4,'Run'),(5,'Happy'),(8,'Eat'),(9,'Sleep'),(10,'Toilet'),(13,'Refuse'),(14,'Sick'),(15,'Hungry'),(33,'Battle idle'),(35,'Battle move'),(40,'Hit'),(42,'Victory'),(43,'Faint')]+[(46+j,'Technique: '+x) for j,x in enumerate(names)]
ln=lambda mm,s_,sl: len(mmd.simulate(mm.anims.anims[mm.anims.table[sl]],len(s_))[0])
for slot,label in CLIPS:
    if slot>=len(om.anims.table) or om.anims.table[slot] is None: continue
    has=slot<len(m.anims.table) and m.anims.table[slot] is not None
    moved=slot in (2,4,33,40,42,43)
    n=ln(om,osk,slot); nd=n if moved else (ln(m,sk,slot) if has else 0)
    A=AB if slot==33 else AV if slot==42 else AL if slot==40 else AI
    total=min(90,max(40,n,nd))
    print(slot,label,total,flush=True)
    for k in range(total):
        i=k%n if slot not in (42,43) else min(k,n-1)
        cw=world(om,osk,pose_of(om,osk,slot,i))
        right=None; rs=sc
        if moved:
            aw=adapted(cw); right=tris(m,sk,aw,sc,staffpos(i,cw,aw) if slot==42 else None)
        elif has:
            right=[(p,uv,d_) for _,p,uv,d_ in P.posed(m,sk,slot,k%nd+1,sc)[0]]
        left=tris(om,osk,cw,es)
        im=Image.new('RGB',(W_*2,W_),P.BG[:3])
        for col,(tr,tx) in enumerate(((left,cur_tim),(right,tim))):
            if tr is None: continue
            hi=min(q[1] for p,_,_ in tr for q in p)
            if hi<-520: tr=[([[q[0],q[1]-520-hi,q[2]] for q in p],uv,d_) for p,uv,d_ in tr]
            buf=bytearray(W_*W_*4)
            animsheet.raster(tr,animsheet.Camera(40,0),tx,W_,0.64,W_/2,W_-70,buf,0,W_,cull=True)
            c=Image.frombytes('RGBA',(W_,W_),bytes(buf)); im.paste(c,(col*W_,0),c)
        d=ImageDraw.Draw(im); d.text((12,10),label+' - current',font=font,fill=(255,255,255))
        d.text((W_+12,10),'DW2 model'+(' (current movement)' if moved else ''),font=font,fill=(255,255,255))
        if right is None: d.text((W_+150,W_//2),'no animation yet',font=font,fill=(255,200,80))
        ff.stdin.write(im.tobytes())
        if k==total//2: sheet.append(im.resize((W_//1,W_//2)))
ff.stdin.close(); ff.wait()
c=Image.new('RGB',(W_*4,W_//2*((len(sheet)+3)//4)))
for j,im in enumerate(sheet): c.paste(im,((j%4)*W_,(j//4)*W_//2))
c.save(sys.argv[2])
