#!/usr/bin/env python3
"""순광 소식통 저녁 동네 뉴스 카드뉴스 생성 (1080x1080 PNG, 매거진·브리핑 스타일).

사용법:
  python3 tools/make_news_card.py --date 2026-12-15 \
      --subtitle "파크골프장 유료화 · 지역상품권 19% 외 4건" \
      --item "[광양] 파크골프장 3곳 내년 직영·유료화|1회 2,000원, 3월 1일부터" \
      --item "[순천] ...|..." \
      --out images/card-news/2026-12-15.png

항목은 게시글 본문에 실은 소식과 같은 건수로 넣는다(최대 6건, 카드와 본문 1:1 —— 본문도 종일 수집분 중 핵심 최대 6건만 선별한다).
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W = H = 1080
HEADER_H = 270
FOOTER_H = 72
PAD = 64

NAVY = (0x14, 0x18, 0x21)
ORANGE = (0xFF, 0x6F, 0x0F)
ORANGE_HEAD = (0xFF, 0x7A, 0x2F)
WHITE = (0xFF, 0xFF, 0xFF)
SUB = (0xCB, 0xD5, 0xE1)
TITLE_C = (0x11, 0x18, 0x27)
SUM_C = (0x64, 0x74, 0x8B)
LINE = (0xE2, 0xE8, 0xF0)
FOOT_BG = (0xF8, 0xFA, 0xFC)

FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]
FONT_CANDIDATES_REG = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]


def font(bold, size):
    for path in FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG:
        if os.path.exists(path):
            # ttc index 1 = KR in Noto CJK collections on Debian/Ubuntu
            try:
                return ImageFont.truetype(path, size, index=1)
            except Exception:
                return ImageFont.truetype(path, size)
    raise SystemExit("Noto Sans CJK 폰트를 찾지 못했습니다.")


def fit(draw, text, bold, max_w, start, min_size=24):
    size = start
    while size > min_size:
        f = font(bold, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return font(bold, min_size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--subtitle", required=True)
    ap.add_argument("--item", action="append", required=True,
                    help="'[지역] 제목|1줄 요약' 형식, 최대 6개")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    items = []
    for raw in args.item[:6]:
        title, _, summary = raw.partition("|")
        items.append((title.strip(), summary.strip()))
    if not items:
        sys.exit("항목이 없습니다.")

    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)

    # 헤더
    d.rectangle([0, 0, W, HEADER_H], fill=NAVY)
    y, m, dd = args.date.split("-")
    d.text((PAD, 52), f"SUN-GWANG BRIEFING | {y}.{m}.{dd}",
           font=font(True, 30), fill=ORANGE_HEAD)
    d.text((PAD, 100), "오늘의 동네 뉴스", font=font(True, 76), fill=WHITE)
    d.text((PAD, 200), args.subtitle,
           font=fit(d, args.subtitle, False, W - PAD * 2, 34), fill=SUB)

    # 본문
    body_top = HEADER_H
    body_bottom = H - FOOTER_H
    slot = (body_bottom - body_top) / len(items)
    num_w = 110
    text_x = PAD + num_w
    text_w = W - text_x - PAD
    for i, (title, summary) in enumerate(items):
        top = body_top + slot * i
        d.text((PAD, top + slot / 2 - 34), f"{i + 1:02d}",
               font=font(True, 56), fill=ORANGE)
        tf = fit(d, title, True, text_w, 40, 26)
        title_h = tf.size + 10
        sum_f = fit(d, summary, False, text_w, 30, 22) if summary else None
        block_h = title_h + ((sum_f.size + 6) if sum_f else 0)
        ty = top + (slot - block_h) / 2
        d.text((text_x, ty), title, font=tf, fill=TITLE_C)
        if sum_f:
            d.text((text_x, ty + title_h), summary, font=sum_f, fill=SUM_C)
        if i < len(items) - 1:
            ly = top + slot
            d.line([PAD, ly, W - PAD, ly], fill=LINE, width=2)

    # 하단 바
    d.rectangle([0, H - FOOTER_H, W, H], fill=FOOT_BG)
    d.text((PAD, H - FOOTER_H + 20), "순광 소식통",
           font=font(True, 30), fill=TITLE_C)
    right = "상세 내용은 아래 본문을 확인하세요"
    rf = font(False, 28)
    d.text((W - PAD - d.textlength(right, font=rf), H - FOOTER_H + 21),
           right, font=rf, fill=SUM_C)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    img.save(args.out, "PNG")
    print(args.out)


if __name__ == "__main__":
    main()
