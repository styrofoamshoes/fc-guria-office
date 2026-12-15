import math
from PIL import Image, ImageDraw, ImageFont
im=Image.open('/home/user/out/renders/plan.jpg').convert('RGB')
W,H=im.size; s=W/42
P=lambda x,y:(W/2+(x-20)*s, H/2-(y-7)*s)
d=ImageDraw.Draw(im,'RGBA')
fb=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',17)
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',13)
fs=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',12)
zones=[(12,11.5,'A  MAIN HALL'),(6,3,'B  meeting room'),(18,1.8,'C  back offices'),(18,4.6,'corridor + shelving'),
       (27.3,13.3,'D  kitchen'),(36.5,11,'E  white room'),(31,2.5,'F  inner office'),(31.5,7,'G  entry zone')]
for x,y,t in zones:
    px,py=P(x,y); w=d.textlength(t,font=fb); d.rectangle([px-w/2-4,py-11,px+w/2+4,py+11],fill=(255,255,255,200)); d.text((px-w/2,py-10),t,font=fb,fill=(20,20,20))
cams={'8534':(31.5,9.6,0),'8535':(31,10.6,-15),'8537':(31.5,7.2,165),'8538':(30.5,6.6,160),'8540':(29,6.6,180),
 '8542':(37.6,7.0,-90),'8545':(38.6,6.8,-110),'8577':(21,9,180),'8578':(11.6,9.5,90),'8579':(3.6,10.5,160),'8580':(4.2,10.2,140),
 '8581':(14.5,10,95),'8582':(2.2,8.2,25),'8583':(2.0,8.8,10),'8584':(1.5,9.4,-5),'8585':(2.6,7.4,-10),'8586':(3.6,7.0,-20),
 '8587':(12.6,7.2,-120),'8588':(14.5,7.6,-150)}
for k,(x,y,h) in cams.items():
    px,py=P(x,y); a=math.radians(h)
    tip=(px+28*math.cos(a), py-28*math.sin(a))
    l=(px+16*math.cos(a+0.45), py-16*math.sin(a+0.45)); r=(px+16*math.cos(a-0.45), py-16*math.sin(a-0.45))
    d.polygon([(px,py),l,tip,r],fill=(230,60,40,170))
    d.ellipse([px-4,py-4,px+4,py+4],fill=(230,60,40))
    d.text((px+6,py+3),k,font=fs,fill=(150,20,10))
# video route
route=[(39.2,7.3),(36,7),(31,7.5),(32.5,9.6),(30.5,6.5),(31,3.5),(29,6.8),(25.5,7.5),(22,8),(14,10),(14,8),(16,6),(18,4.6),(22,4.6),(18,7.5),(10,8.5),(7,7.5),(10,7),(3,9),(2,12),(8,10),(20,9),(24.3,7.5),(27,9),(27,12.5),(26,8),(28,7)]
pts=[P(*p) for p in route]; d.line(pts,fill=(30,110,220,220),width=3)
for i,(t,p) in enumerate([('0:00',route[0]),('0:24',route[8]),('0:38',route[12]),('1:00',route[16]),('1:10',route[18]),('1:24',route[22]),('1:34',route[24])]):
    px,py=P(*p); d.ellipse([px-5,py-5,px+5,py+5],fill=(30,110,220)); d.text((px+6,py-16),t,font=fs,fill=(20,70,170))
# north arrow label
d.text(P(16,15.0),'WINDOW WALL (8 arched windows)',font=fs,fill=(60,60,60))
im2=Image.new('RGB',(W,H+40),(255,255,255)); im2.paste(im,(0,0)); 
d2=ImageDraw.Draw(im2)
yb=H+20; d2.line([20,yb,20+5*s,yb],fill=(0,0,0),width=3); d2.text((26+5*s,yb-8),'5 m  (all dimensions estimated from photos)',font=f,fill=(0,0,0))
lx=520; d2.polygon([(lx,yb),(lx+14,yb-5),(lx+14,yb+5)],fill=(230,60,40)); d2.text((lx+20,yb-8),'photo position + view direction',font=f,fill=(0,0,0))
lx=800; d2.line([lx,yb,lx+30,yb],fill=(30,110,220),width=3); d2.text((lx+36,yb-8),'video walk route (time stamps)',font=f,fill=(0,0,0))

im2.save('/mnt/project-files/rhino-office/01_photo_video_map_plan.jpg',quality=90)
