"""Video: per state Agumon | Greymon (references) | WarGreymon before (feet from Agumon, floor-limited) | WarGreymon after (feet into the ground); front, side, mirrored side, whole body and legs zoom.
Usage: render_feet_from_agumon.py PKLDIR OUT.mp4 [only_state_index*100+tick -> prints one frame dir]"""
import sys,os,pickle,subprocess,tempfile,shutil; sys.path[:0]=['/tmp/council/wolf3b','/tmp/council/wolf4','/tmp/ww']
HERE=os.path.dirname(os.path.abspath(__file__))
from render4 import *
na,ma,ska,tima=B.load(3); ng,mg,skg,timg=B.load(5); nw,mw,skw,timw=B.load(373)
KEEP_W={0,1,10,11,12,13,14,15}; KEEP_A={0,1,13,15,16,17,19,20,21}; KEEP_G={0,1,14,18,19,20,21,22,23,24,25}
STATES=[('TIRED WALK','tired_walk',3,62),('WALK','walk',2,48),('RUN','run',4,48)]
CW,CH,HDR=270,200,34; NC=4
YAWS=(0,90,-90); NAMES=('FRONT','SIDE','SIDE MIRRORED')
f1=ImageFont.load_default(size=19); f2=ImageFont.load_default(size=14)
def cellk(m,sk,tim,pose,rz,yaw,SC,keep,lift=0):
    q=[list(v) for v in pose]; q[0]=list(q[0]); q[0][8]=0
    tr=[t for t in tris_of(m,sk,q,1.0) if keep is None or t[0] in keep]
    sp=P.Sprite(tr,yaw,SC,tim); a=np.array(sp.picture.convert('RGB')); ox,oy=sp.at((0,lift,0))[:2]
    c=np.zeros((CH,CW,3),np.uint8); c[:]=np.array(BG)
    px,py=int(round(CW/2-ox)),int(round(CH-40-oy)); h,w=a.shape[:2]
    mk=np.any(a!=np.array(BG),axis=2)
    y0,x0=max(py,0),max(px,0); y1,x1=min(py+h,CH),min(px+w,CW)
    c[y0:y1,x0:x1][mk[y0-py:y1-py,x0-px:x1-px]]=a[y0-py:y1-py,x0-px:x1-px][mk[y0-py:y1-py,x0-px:x1-px]]
    im=Image.fromarray(c); d=ImageDraw.Draw(im); gy=CH-40
    d.line([(0,gy),(CW,gy)],fill=(110,110,120),width=1)
    if yaw in (90,-90):
        for k in range(-60,60):
            x=sp.at((0,lift,k*100-rz))[0]+px
            if 0<=x<CW: d.line([(x,gy),(x,gy+8)],fill=(200,200,120),width=2)
    return im
def load(st,slot):
    b=pickle.load(open(os.path.join(HERE,st+'_feet_agumon.pkl'),'rb')); a=pickle.load(open(os.path.join(PKL,st+'_feet_ground.pkl'),'rb'))
    g=clip(ma,ska,slot); gg=clip(mg,skg,slot); return b,a,(g,gg)
def frame(S,i):
    title,st,slot,total=S; b,a,(g,gg)=D[st]; Nw=len(b)-1; Na=len(g)-1; Ng=len(gg)-1
    o=Image.new('RGB',(CW*NC,HDR+CH*6),BG); dr=ImageDraw.Draw(o); dr.text((6,6),title+'  -  feet only (WarGreymon bones 12, 15)  -  ground line = grey',font=f1,fill=INK)
    t=i%Nw; ta=int(round(t*Na/Nw))%Na; tg=int(round(t*Ng/Nw))%Ng
    cols=(('AGUMON (reference)',ma,ska,tima,g[ta],KEEP_A,0.5,0.85,0),('GREYMON (reference)',mg,skg,timg,gg[tg],KEEP_G,0.25,0.4,0),('WG before (limited)',mw,skw,timw,b[t],KEEP_W,0.42,0.7,-40),('WG AFTER (claws dip)',mw,skw,timw,a[t],KEEP_W,0.42,0.7,-40))
    for c,(lab,m,sk,tim,pose,keep,sf,sz,lift) in enumerate(cols):
        for r,yaw in enumerate(YAWS):
            o.paste(cellk(m,sk,tim,pose,pose[0][8],yaw,sf,None,0),(c*CW,HDR+r*CH))
            o.paste(cellk(m,sk,tim,pose,pose[0][8],yaw,sz,keep,lift if m is mw else 0),(c*CW,HDR+(3+r)*CH))
        dr.text((c*CW+6,HDR+6),lab,font=f1,fill=INK)
    for r,nm in enumerate(NAMES): dr.text((6,HDR+24+r*CH),nm,font=f2,fill=(150,150,160)); dr.text((6,HDR+24+(3+r)*CH),nm+' / legs',font=f2,fill=(150,150,160))
    dr.text((CW*NC-110,HDR+CH*6-18),f'tick {t}/{Nw}',font=f2,fill=(160,160,170))
    return o
if __name__=='__main__':
    PKL=sys.argv[1]; D={st:load(st,slot) for _,st,slot,_ in STATES}
    os.makedirs('/tmp/fa/fr',exist_ok=True); d=tempfile.mkdtemp(dir='/tmp/fa/fr'); k=0
    only=int(sys.argv[3]) if len(sys.argv)>3 else None
    for si,S in enumerate(STATES):
        for i in range(S[3]):
            if only is not None and (si,i)!=(only//100,only%100): continue
            frame(S,i).save(f'{d}/{k:04d}.png'); k+=1
    if only is not None: print(d); sys.exit()
    ff=os.path.expanduser('~/.local/bin/ffmpeg')
    subprocess.run([ff,'-y','-loglevel','error','-framerate','12','-i',d+'/%04d.png','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p','-crf','24',sys.argv[2]],check=True)
    shutil.rmtree(d); print('ok',k)
