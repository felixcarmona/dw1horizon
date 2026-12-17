import sys,os,pickle,subprocess,tempfile,shutil; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4')
from render4 import *
nw,mw,skw,timw=B.load(373); nb=len(skw)
newm=mmd.MMD.parse(open('/tmp/council/wargreymon/poor/new.MMD','rb').read(),nb)
def pk(f): return pickle.load(open(f,'rb'))
def seq(fr):
    T=fr[-1][0][8]-fr[0][0][8]; return fr[:-1],T
SEGS=[('FIELD IDLE (slot 0)',seq(clip(mw,skw,0)),seq(clip(newm,skw,0)),64),
 ('POOR-CONDITION IDLE (slots 1/14/18)',seq(clip(mw,skw,1)),seq(clip(newm,skw,1)),40),
 ('WALK (slot 2)',seq(clip(mw,skw,2)),seq(pk('/tmp/council/wolf4/new_2.pkl')),48),
 ('TIRED WALK (slot 3)',seq(clip(mw,skw,3)),seq(pk('/tmp/council/wolf4/new_3.pkl')),70),
 ('RUN (slot 4)',seq(clip(mw,skw,4)),seq(pk('/tmp/council/wolf3b/new_dec.pkl')),48)]
CW,CH,SC,HDR=290,250,0.42,34
f1=ImageFont.load_default(size=19); f2=ImageFont.load_default(size=14)
YAWS=(0,90,-90); NAMES=('FRONT','SIDE','SIDE MIRRORED')
def frame(seg,i):
    title,(b,bT),(n,nT),_=seg
    o=Image.new('RGB',(CW*2,HDR+CH*3),BG); dr=ImageDraw.Draw(o)
    dr.text((6,6),title,font=f1,fill=INK)
    for c,(lab,fr,T) in enumerate((('before (in game today)',b,bT),('new (preview)',n,nT))):
        L=len(fr); pose=fr[i%L]; rz=pose[0][8]+T*(i//L)
        for r,yaw in enumerate(YAWS):
            o.paste(cell(mw,skw,timw,pose,rz,yaw,SC,CW,CH,0),(c*CW,HDR+r*CH))
        dr.text((c*CW+6,HDR+CH*3-34),lab,font=f2,fill=INK); dr.text((c*CW+6,HDR+CH*3-18),f'tick {i%L}/{L}',font=f2,fill=(160,160,170))
    for r,nm in enumerate(NAMES): dr.text((6,HDR+6+r*CH),nm,font=f2,fill=(150,150,160))
    return o
d=tempfile.mkdtemp(dir='/tmp/council/wargreymon/all'); k=0
for s in SEGS:
    for i in range(s[3]): frame(s,i).save(f'{d}/{k:04d}.png'); k+=1
ff=os.path.expanduser('~/.local/bin/ffmpeg')
subprocess.run([ff,'-y','-loglevel','error','-framerate','12','-i',d+'/%04d.png','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p','-crf','24','/tmp/council/wargreymon/all-animations-front-side.mp4'],check=True)
shutil.rmtree(d)
# still grid: per segment 2 rows (before/new) x 4 phases, front and side
GW,GH=240,230; SC2=0.4
G=Image.new('RGB',(GW*8,HDR+(GH*4+30)*0+len(SEGS)*(GH*2+26)),BG); dr=ImageDraw.Draw(G)
y=0
for title,(b,bT),(n,nT),_ in SEGS:
    dr.text((6,y+4),title+'   (left half FRONT, right half SIDE; top row before, bottom row new)',font=f2,fill=INK); y+=26
    for r,(fr,T) in enumerate(((b,bT),(n,nT))):
        L=len(fr)
        for v,yaw in enumerate((0,90)):
            for q in range(4):
                t=int(L*q/4); G.paste(cell(mw,skw,timw,fr[t],fr[t][0][8],yaw,SC2,GW,GH,0),((v*4+q)*GW,y+r*GH))
    y+=GH*2
G=G.crop((0,0,GW*8,y)); G.save('/tmp/council/wargreymon/all-animations-front-side-grid.png')
print('ok',k)
