from PIL import Image, ImageDraw, ImageFont
FB="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FR="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
def F(p,s): return ImageFont.truetype(p,s)
# mart 자극적
img=Image.new("RGB",(1080,1080),(255,214,64)); d=ImageDraw.Draw(img)
d.rectangle([0,0,1080,230],fill=(220,30,30))
d.text((50,20),"절임배추 32,000원!",font=F(FB,88),fill=(255,255,255))
d.text((55,145),"광양 하나로마트 본점·순천 파머스마켓 오늘 마감",font=F(FB,42),fill=(255,220,180))
y=280
for region,items in [("광양 하나로마트 본점",[("절임배추 10kg","32,000원"),("두부 300g","5,480원")]),
                     ("순천 파머스마켓",[("영광굴비 10미","9,800원"),("요거트 4입","5,980원")])]:
    d.rounded_rectangle([50,y,1030,y+300],28,fill=(255,255,255))
    d.rectangle([50,y,430,y+70],fill=(30,30,30)); d.text((75,y+8),region,font=F(FB,44),fill=(255,214,64))
    yy=y+95
    for name,price in items:
        d.text((80,yy),name,font=F(FB,46),fill=(30,30,30))
        w=d.textlength(price,font=F(FB,64)); d.text((1000-w,yy-12),price,font=F(FB,64),fill=(220,30,30)); yy+=105
    y+=335
d.text((50,990),"순광 소식통 · 전체 품목은 글에서!",font=F(FB,36),fill=(120,60,0))
img.save("/home/hatch/workspace/sungwang-sync/images/sample/mart-card-sample2.png")
# deadline 자극적
img=Image.new("RGB",(1080,1080),(25,25,35)); d=ImageDraw.Draw(img)
d.rectangle([0,0,1080,230],fill=(255,90,0))
d.text((50,20),"오늘 마감 4건!",font=F(FB,100),fill=(255,255,255))
d.text((55,155),"여수 일 85,600원 · 광양 월 138만 원",font=F(FB,44),fill=(255,230,200))
rows=[("[여수] 공공산림가꾸기 조사단 1명","일 85,600원 · 오늘 마감"),("[광양] 상수도 민간검침원 1명","월 138만 원 · 오늘 마감"),("[광양] 고향사랑기부 추첨","200명 1만 원권 · 오늘 마감"),("[순천] 청년수당 신청","월 30만 원 · 오늘 마감")]
y=280
for name,val in rows:
    d.rounded_rectangle([50,y,1030,y+155],24,fill=(255,255,255))
    d.rectangle([50,y,70,y+155],fill=(255,90,0))
    d.text((110,y+22),name,font=F(FB,46),fill=(25,25,35))
    d.text((110,y+82),val,font=F(FB,48),fill=(220,30,30)); y+=185
d.text((50,1025),"순광 소식통 · 신청은 글에서!",font=F(FB,36),fill=(180,180,195))
img.save("/home/hatch/workspace/sungwang-sync/images/sample/deadline-card-sample2.png")
print("ok")
