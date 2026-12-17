import sys,os,pickle,subprocess,tempfile,shutil; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4'); sys.path.insert(0,'/tmp/ww')
from render4 import *
KEEP={0,1,10,11,12,13,14,15}
nw,mw,skw,timw=B.load(373)
PK='./tools/models/field_animations/previews/wargreymon/'  # repo checkout root
def pk(f): return pickle.load(open(f,'rb'))
def seq(fr): return fr[:-1],fr[-1][0][8]-fr[0][0][8]
SEGS=[('TIRED WALK (slot 3)',seq(pk(PK+'tired_walk_shin_polish.pkl')),seq(pk('/tmp/ww/ft/tired_walk_feet.pkl')),62),
 ('WALK (slot 2)',seq(pk(PK+'walk_shin_polish.pkl')),seq(pk('/tmp/ww/ft/walk_feet.pkl')),48),
 ('RUN (slot 4)',seq(pk(PK+'run_shin_polish.pkl')),seq(pk('/tmp/ww/ft/run_feet.pkl')),48)]
CW,CH,HDR=230,250,34
YAWS=(0,90,-90); NAMES=('FRONT','SIDE','SIDE MIRRORED')
f1=ImageFont.load_default(size=19); f2=ImageFont.load_default(size=14)
def cellk(pose,rz,yaw,SC,keep,lift=0):
    q=[list(v) for v in pose]
    tr=[t for t in tris_of(mw,skw,q,1.0) if keep is None or t[0] in keep]
    sp=P.Sprite(tr,yaw,SC,timw); a=np.array(sp.picture.convert('RGB')); ox,oy=sp.at((0,lift,0))[:2]
    c=np.zeros((CH,CW,3),np.uint8); c[:]=np.array(BG)
    px,py=int(round(CW/2-ox)),int(round(CH-40-oy)); h,w=a.shape[:2]
    mk=np.any(a!=np.array(BG),axis=2)
    y0,x0=max(py,0),max(px,0); y1,x1=min(py+h,CH),min(px+w,CW)
    c[y0:y1,x0:x1][mk[y0-py:y1-py,x0-px:x1-px]]=a[y0-py:y1-py,x0-px:x1-px][mk[y0-py:y1-py,x0-px:x1-px]]
    im=Image.fromarray(c); d=ImageDraw.Draw(im); gy=CH-40
    d.line([(0,gy),(CW,gy)],fill=(110,110,120),width=1)
    if yaw in (90,-90):
        for k in range(-60,60):
            z=k*100-rz
            x=sp.at((0,lift,z))[0]+px
            if 0<=x<CW: d.line([(x,gy),(x,gy+8)],fill=(200,200,120),width=2)
    return im
def frame(seg,i):
    title,(b,bT),(n,nT),_=seg
    o=Image.new('RGB',(CW*4,HDR+CH*3),BG); dr=ImageDraw.Draw(o); dr.text((6,6),title+'  -  feet only changed',font=f1,fill=INK)
    for c,(lab,fr,T,mode) in enumerate((('before: full',b,bT,'full'),('after: full',n,nT,'full'),('before: legs zoom',b,bT,'z'),('after: legs zoom',n,nT,'z'))):
        L=len(fr); pose=fr[i%L]; rz=pose[0][8]+T*(i//L)
        q=[list(v) for v in pose]; q[0]=list(q[0]); q[0][8]=0
        for r,yaw in enumerate(YAWS):
            im=cellk(q,rz,yaw,0.42,None) if mode=='full' else cellk(q,rz,yaw,0.7,KEEP,lift=-40)
            o.paste(im,(c*CW,HDR+r*CH))
        dr.text((c*CW+6,HDR+CH*3-34),lab,font=f2,fill=INK); dr.text((c*CW+6,HDR+CH*3-18),f'tick {i%L}/{L}',font=f2,fill=(160,160,170))
    for r,nm in enumerate(NAMES): dr.text((6,HDR+6+r*CH),nm,font=f2,fill=(150,150,160))
    return o
if __name__=='__main__':
    os.makedirs('/tmp/ww/fr',exist_ok=True); d=tempfile.mkdtemp(dir='/tmp/ww/fr'); k=0
    only=int(sys.argv[1]) if len(sys.argv)>1 else None
    for si,s in enumerate(SEGS):
        for i in range(s[3]):
            if only is not None and (si,i)!=(only//100,only%100): continue
            frame(s,i).save(f'{d}/{k:04d}.png'); k+=1
    if only is not None: print(d); sys.exit()
    ff=os.path.expanduser('~/.local/bin/ffmpeg')
    out='/tmp/council/wargreymon/feet-polish-v1.mp4'
    subprocess.run([ff,'-y','-loglevel','error','-framerate','12','-i',d+'/%04d.png','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p','-crf','24',out],check=True)
    shutil.rmtree(d); print('ok',k)
