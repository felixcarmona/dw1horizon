import sys,os,pickle,subprocess,tempfile,shutil; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4'); sys.path.insert(0,'/tmp/ww')
from render4 import *
import waist
KEEP={0,1,10,11,12,13,14,15,16,17,18}
nw,mw,skw,timw=B.load(373)
P='.'  # this folder
def pk(f): return pickle.load(open(f,'rb'))
def seq(fr): return fr[:-1],fr[-1][0][8]-fr[0][0][8]
# before = the previous preview of each state (as sent to the council), new = polished
SEGS=[('POOR-CONDITION IDLE (slots 1/14/18)',seq(pk('/tmp/ww/poor_after.pkl')),seq(pk('/tmp/ww/poor_v2.pkl')),60),
 ('WALK (slot 2): tag capped',seq(pk(P+'new_2.pkl')),seq(pk('/tmp/ww/walk_v2.pkl')),48),
 ('TIRED WALK (slot 3): tag capped',seq(pk('/tmp/ww/tired_after.pkl')),seq(pk('/tmp/ww/tired_v2.pkl')),62)]
CW,CH,HDR=230,250,34; SC=0.42; SCW=0.75
YAWS=(0,90,-90); NAMES=('FRONT','SIDE','SIDE MIRRORED')
f1=ImageFont.load_default(size=19); f2=ImageFont.load_default(size=14)
def cellw(pose,rz,yaw):
    q=[list(v) for v in pose]; q[0]=list(q[0]); q[0][8]=0
    return waist.cellf(mw,skw,timw,q,yaw,SCW,CW,CH,KEEP)
def frame(seg,i):
    title,(b,bT),(n,nT),_=seg
    o=Image.new('RGB',(CW*4,HDR+CH*3),BG); dr=ImageDraw.Draw(o); dr.text((6,6),title,font=f1,fill=INK)
    for c,(lab,fr,T,mode) in enumerate((('before (previous polish)',b,bT,'full'),('new',n,nT,'full'),('before: waist',b,bT,'w'),('new: waist',n,nT,'w'))):
        L=len(fr); pose=fr[i%L]; rz=pose[0][8]+T*(i//L)
        for r,yaw in enumerate(YAWS):
            im=cell(mw,skw,timw,pose,rz,yaw,SC,CW,CH,0) if mode=='full' else cellw(pose,rz,yaw)
            o.paste(im,(c*CW,HDR+r*CH))
        dr.text((c*CW+6,HDR+CH*3-34),lab,font=f2,fill=INK); dr.text((c*CW+6,HDR+CH*3-18),f'tick {i%L}/{L}',font=f2,fill=(160,160,170))
    for r,nm in enumerate(NAMES): dr.text((6,HDR+6+r*CH),nm,font=f2,fill=(150,150,160))
    return o
os.makedirs('/tmp/ww/fr',exist_ok=True); d=tempfile.mkdtemp(dir='/tmp/ww/fr'); k=0
for s in SEGS:
    for i in range(s[3]): frame(s,i).save(f'{d}/{k:04d}.png'); k+=1
ff=os.path.expanduser('~/.local/bin/ffmpeg')
out='/tmp/council/wargreymon/waist-armor-polish-v2.mp4'
subprocess.run([ff,'-y','-loglevel','error','-framerate','12','-i',d+'/%04d.png','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p','-crf','24',out],check=True)
shutil.rmtree(d)
GW,GH=230,250; y=0
G=Image.new('RGB',(GW*8,len(SEGS)*(GH*4+26)),BG); dr=ImageDraw.Draw(G)
for title,(b,bT),(n,nT),_ in SEGS:
    dr.text((6,y+4),title+'   (rows: before front, before side, new front, new side; 4 phases full, then 4 phases waist only)',font=f2,fill=INK); y+=26
    for r,(fr,yaw) in enumerate(((b,0),(b,90),(n,0),(n,90))):
        L=len(fr)
        for q in range(4):
            t=int(L*q/4); G.paste(cell(mw,skw,timw,fr[t],fr[t][0][8],yaw,SC,GW,GH,0),(q*GW,y+r*GH)); G.paste(cellw(fr[t],0,yaw),((4+q)*GW,y+r*GH))
    y+=GH*4
G.crop((0,0,GW*8,y)).save('/tmp/council/wargreymon/waist-armor-polish-v2-grid.png'); print('ok',k)
