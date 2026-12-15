import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
rng=np.random.default_rng(7)
OUT='/home/user/out/tex/'
def noise(h,w,scale,seed):
    r=np.random.default_rng(seed)
    small=r.random((max(2,h//scale),max(2,w//scale))).astype(np.float32)
    im=Image.fromarray((small*255).astype(np.uint8)).resize((w,h),Image.BICUBIC)
    return np.asarray(im).astype(np.float32)/255
# ---------- floor: 3m x 3m, planks 0.15 along u ----------
N=2048; rows=20; ph=N/rows
img=np.zeros((N,N,3),np.float32); bump=np.full((N,N),200,np.float32)
grain=noise(N,N*1,1,1)
g2=np.asarray(Image.fromarray((rng.random((N,64))*255).astype(np.uint8)).resize((N*1,N),Image.BICUBIC)).astype(np.float32)/255  # stretched along u
g2=np.asarray(Image.fromarray((rng.random((N//2,24))*255).astype(np.uint8)).resize((N,N),Image.BICUBIC)).astype(np.float32)/255
base=np.array([98,50,30],np.float32)
for r in range(rows):
    y0=int(r*ph); y1=int((r+1)*ph)
    # plank joints along u, wrapping
    x=rng.integers(0,N); 
    joints=[]
    while len(joints)<3:
        joints.append(x%N); x+=rng.integers(int(N*0.3),int(N*0.6))
    tone=rng.uniform(0.82,1.12); hue=rng.uniform(-6,6)
    col=base*tone+np.array([hue,0,-hue*0.5])
    img[y0:y1]=col
    bump[y0:y0+3]=60; img[y0:y0+3]=[40,16,8]
    for j in joints:
        img[y0:y1,max(0,j-1):j+2]=[45,18,9]; bump[y0:y1,max(0,j-1):j+2]=60
    # nail heads
    for j in joints:
        for dy in (0.3,0.7):
            yy=int(y0+dy*ph); xx=(j+12)%N
            img[yy-3:yy+3,xx-3:xx+3]*=0.55
gr=(g2-0.5)*0.22+ (grain-0.5)*0.08
img*= (1+gr)[...,None]
# wear: lighter spots
wear=noise(N,N,128,9); img*= (0.93+0.14*wear)[...,None]
Image.fromarray(np.clip(img,0,255).astype(np.uint8)).save(OUT+'floor_wood_glossy.jpg',quality=90)
Image.fromarray(np.clip(bump,0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1)).save(OUT+'floor_wood_bump.jpg',quality=90)
# ---------- brick: 2.0 x 1.2 m, 8 bricks x 16 courses ----------
W,H=2048,1229; bw=W/8; ch=H/16; mort=int(0.012/2.0*W)
img=np.zeros((H,W,3),np.float32); img[:]=[188,162,122]  # mortar
bump=np.full((H,W),70,np.float32)
pal=np.array([[182,102,56],[160,84,48],[196,132,78],[206,160,102],[148,78,46],[176,116,74],[168,132,100],[190,110,60]],np.float32)
nz=noise(H,W,6,3); nz2=noise(H,W,40,4)
for c in range(16):
    off=bw/2 if c%2 else 0
    y0=int(c*ch)+mort//2; y1=int((c+1)*ch)-mort//2
    for b in range(-1,9):
        x0=int(b*bw+off)+mort//2; x1=int((b+1)*bw+off)-mort//2
        col=pal[rng.integers(len(pal))]*rng.uniform(0.85,1.1)
        xs=np.arange(x0,x1)%W
        img[y0:y1][:,xs]=col
        bump[y0:y1][:,xs]=210+rng.uniform(-25,15)
mask=(bump>120)
img*= (0.8+0.35*nz)[...,None]
img*= (0.85+0.25*nz2)[...,None]
# salt / plaster remnants

sp=noise(H,W,90,12); a=np.clip((sp-0.72)*4,0,0.3)[...,None]; img=img*(1-a)+np.array([210,195,165])*a
Image.fromarray(np.clip(img,0,255).astype(np.uint8)).save(OUT+'brick.jpg',quality=90)
Image.fromarray(np.clip(bump*(0.85+0.3*nz),0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)).save(OUT+'brick_bump.jpg',quality=90)
# ---------- old timber beams 2x2m ----------
N=1024
g=np.asarray(Image.fromarray((rng.random((N//3,20))*255).astype(np.uint8)).resize((N,N),Image.BICUBIC)).astype(np.float32)/255
n2=noise(N,N,30,21)
img=np.array([78,58,42],np.float32)*(0.75+0.45*g)[...,None]*(0.85+0.3*n2)[...,None]
Image.fromarray(np.clip(img,0,255).astype(np.uint8)).save(OUT+'timber_beam.jpg',quality=90)
# ---------- anthracite paint (subtle roller texture) 2x2m ----------
n=noise(1024,1024,3,31)*0.5+noise(1024,1024,60,32)*0.5
img=np.array([70,77,83],np.float32)*(0.96+0.08*n)[...,None]
Image.fromarray(np.clip(img,0,255).astype(np.uint8)).save(OUT+'anthracite_paint.jpg',quality=90)
# ---------- sign 1.8 x 2.5 ----------
S=Image.new('RGB',(900,1250),(238,236,232)); d=ImageDraw.Draw(S)
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',110)
t='F.C. GURIA'; w=d.textlength(t,font=f); d.text(((900-w)/2,330),t,font=f,fill=(110,112,115))
S.save(OUT+'fc_guria_sign.jpg',quality=92)
print('ok')
# ---------- aged vault brick (darker, sooty, lime patches) ----------
b=np.asarray(Image.open(OUT+'brick.jpg')).astype(np.float32)
H,W=b.shape[:2]
g=b.mean(axis=2,keepdims=True); v=b*0.55+g*0.45
v*= (0.55+0.35*noise(H,W,50,41))[...,None]
lime=np.clip((noise(H,W,120,42)-0.6)*3,0,0.45)[...,None]
v=v*(1-lime)+np.array([190,175,150])*lime
Image.fromarray(np.clip(v,0,255).astype(np.uint8)).save(OUT+'brick_vault_aged.jpg',quality=90)
