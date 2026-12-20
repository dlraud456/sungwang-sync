from PIL import Image, ImageDraw, ImageFont
FB="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
def F(s): return ImageFont.truetype(FB,s)
ef=ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",109)
def emoji(ch,size=110):
    im=Image.new("RGBA",(160,160),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.text((10,10),ch,font=ef,embedded_color=True)
    im=im.crop(im.getbbox()); return im.resize((size,size))
# mart big
img=Image.new("RGB",(1080,1080),(255,214,64)); d=ImageDraw.Draw(img)
d.rectangle([0,0,1080,265],fill=(220,30,30))
d.text((45,18),"절임배추 32,000원!",font=F(92),fill=(255,255,255))
d.text((50,140),"광양 하나로마트 본점·순천 파머스마켓",font=F(50),fill=(255,220,180))
d.text((50,198),"오늘 마감 특가",font=F(44),fill=(255,220,180))
y=295
for region,items in [("광양 하나로마트 본점",[("절임배추 10kg","32,000원"),("두부 300g","5,480원")]),
                     ("순천 파머스마켓",[("영광굴비 10미","9,800원"),("요거트 4입","5,980원")])]:
    d.rounded_rectangle([45,y,1035,y+315],28,fill=(255,255,255))
    d.rectangle([45,y,560,y+78],fill=(30,30,30)); d.text((70,y+8),region,font=F(50),fill=(255,214,64))
    yy=y+105
    for name,price in items:
        d.text((70,yy),name,font=F(54),fill=(30,30,30))
        w=d.textlength(price,font=F(72)); d.text((1010-w,yy-14),price,font=F(72),fill=(220,30,30)); yy+=112
    y+=345
d.text((45,1005),"순광 소식통 · 전체 품목은 글에서!",font=F(42),fill=(120,60,0))
img=img.convert("RGBA"); img.alpha_composite(emoji("🛒",110),(945,270))
img.convert("RGB").save("/home/hatch/workspace/sungwang-sync/images/sample/mart-card-big.png")
# deadline big
img=Image.new("RGB",(1080,1080),(25,25,35)); d=ImageDraw.Draw(img)
d.rectangle([0,0,1080,250],fill=(255,90,0))
d.text((45,18),"오늘 마감 4건!",font=F(104),fill=(255,255,255))
d.text((50,150),"여수 일 85,600원 · 광양 월 138만 원",font=F(50),fill=(255,230,200))
rows=[("[여수] 공공산림가꾸기 조사단 1명","일 85,600원 · 오늘 마감"),("[광양] 상수도 민간검침원 1명","월 138만 원 · 오늘 마감"),("[광양] 고향사랑기부 추첨","200명 1만 원권 · 오늘 마감"),("[순천] 청년수당 신청","월 30만 원 · 오늘 마감")]
y=295
for name,val in rows:
    d.rounded_rectangle([45,y,1035,y+158],24,fill=(255,255,255))
    d.rectangle([45,y,68,y+165],fill=(255,90,0))
    d.text((100,y+20),name,font=F(52),fill=(25,25,35))
    d.text((100,y+88),val,font=F(56),fill=(220,30,30)); y+=182
d.text((45,1018),"순광 소식통 · 신청은 글에서!",font=F(42),fill=(180,180,195))
img=img.convert("RGBA"); img.alpha_composite(emoji("⏰",110),(945,270))
img.convert("RGB").save("/home/hatch/workspace/sungwang-sync/images/sample/deadline-card-big.png")
print("ok")
