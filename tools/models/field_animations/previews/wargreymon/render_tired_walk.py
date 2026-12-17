import sys,os,pickle,subprocess,tempfile,shutil; sys.path.insert(0,'/tmp/council/wolf3b'); sys.path.insert(0,'/tmp/council/wolf4')
from render4 import *
PK=sys.argv[1]; OUTV=sys.argv[2]; OUTG=sys.argv[3]
nw,mw,skw,timw=B.load(373); n48,m48,sk48,t48=B.load(48)
def seq(fr): return fr[:-1],fr[-1][0][8]-fr[0][0][8]
leo,leoT=seq(clip(m48,sk48,3)); old,oldT=seq(clip(mw,skw,3)); new,newT=seq(pickle.load(open(PK,'rb')))
L=len(new); print('ticks',len(leo),len(old),len(new))
SC,CW,CH,HDR=0.5,300,330,34
f1=ImageFont.load_default(size=17); f3=ImageFont.load_default(size=13)
def pose(fr,T,idx,lp): p=fr[idx%len(fr)]; return p,p[0][8]+T*lp
def cols(i):
    lp=i//L; ph=i%L
    return [('Leomon tired walk (reference)',m48,sk48,t48,)+pose(leo,leoT,ph*len(leo)//L,lp),
            ('WarGreymon before (in game)',mw,skw,timw)+pose(old,oldT,ph*len(old)//L,lp),
            ('WarGreymon new (Leomon motion)',mw,skw,timw)+pose(new,newT,ph,lp)]
def frame(i):
    o=Image.new('RGB',(CW*3,HDR+CH*2),BG); dr=ImageDraw.Draw(o)
    for k,(lab,m,sk,tim,p,rz) in enumerate(cols(i)):
        for r,yaw in enumerate((0,90)): o.paste(cell(m,sk,tim,p,rz,yaw,SC,CW,CH,0),(k*CW,HDR+r*CH))
        dr.text((k*CW+6,7),lab,font=f1,fill=INK)
    for r,nm in enumerate(('FRONT','SIDE')): dr.text((6,HDR+6+r*CH),nm,font=f3,fill=(150,150,160))
    return o
d=tempfile.mkdtemp(dir='/tmp/council/wargreymon/all'); n=L*4
for i in range(n): frame(i).save(f'{d}/{i:04d}.png')
ff=os.path.expanduser('~/.local/bin/ffmpeg')
for nm,fps in (('slow',8),('fast',16)):
    subprocess.run([ff,'-y','-loglevel','error','-framerate',str(fps),'-i',d+'/%04d.png','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p','-crf','22',f'{d}/{nm}.mp4'],check=True)
open(d+'/list.txt','w').write("file 'slow.mp4'\nfile 'fast.mp4'\nfile 'fast.mp4'\n")
subprocess.run([ff,'-y','-loglevel','error','-f','concat','-safe','0','-i',d+'/list.txt','-c','copy',OUTV],check=True)
shutil.rmtree(d)
GW,GH=300,330; ph=[0,8,16,24]
G=Image.new('RGB',(GW*4,HDR+GH*6),BG); dr=ImageDraw.Draw(G)
for r in range(6):
    k,yaw=divmod(r,2)
    for q,t in enumerate(ph):
        lab,m,sk,tim,p,rz=cols(t)[k]; G.paste(cell(m,sk,tim,p,rz,(0,90)[yaw],0.45,GW,GH,0),(q*GW,HDR+r*GH))
    dr.text((6,HDR+r*GH+4),('Leomon','WarGreymon before','WarGreymon new')[k]+(' front',' side')[yaw],font=f3,fill=INK)
dr.text((6,7),f'Tired walk, phases {ph} of {L}: Leomon reference / WarGreymon before / WarGreymon new',font=f1,fill=INK)
G.save(OUTG)
