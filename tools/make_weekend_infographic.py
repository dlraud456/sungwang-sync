#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""순광 소식통 금·토·일 주말 모음 글 인포그래픽 생성기 (1080x1080 PNG).

AI 이미지 생성 대신 이 스크립트(Pillow)로만 만든다 — 토큰·비용을 거의 쓰지 않는다.
글 성격에 맞춰 두 가지 모드를 쓴다.

  editorial  시안 1 · 신문·매거진 1면 에디토리얼형
             → 금요일 12:00 `[이번 주 축제 모음]`(주말 특집판 느낌), 정보·에세이형 모음
             크림 배경(#F6F1E7) · 세리프 헤드라인(NotoSerifCJKkr) + 산세리프 본문(NotoSansCJKkr)
             상단 마스트헤드 `순광 소식통 · 주말 특집판` + 발행일 · 2단 칼럼 · 하단 흑백 안내 박스
  calendar   시안 3 · 주간 달력(캘린더) 플래너형
             → 토요일 18:00 `[주간 일자리 모음]`(다음 주 월~금 채용·마감 일정),
               일요일 12:00 `[다음 주 마감 임박]`(다음 주 요일별 마감일)
             다이어리 종이(#FFFFFF, 배경 #EFECE6) · 상단 링 바인더 · 요일/마감 구간 열
             (기본 금 #EA580C / 토 #2563EB / 일 #059669, `columns`로 월~금 등 자유 지정)
             · 마스킹테이프(#FDE68A) 스티커 카드

사용법 (JSON):
  python3 tools/make_weekend_infographic.py --mode editorial --json spec.json \
      --out images/weekend/2026-12-20-jobs.png

사용법 (CLI):
  python3 tools/make_weekend_infographic.py --mode calendar \
      --title "주간 일자리 모음" --subtitle "순천·광양·여수 공공·대기업 채용 정리" \
      --date 2026-12-20 --columns "월 12/21,화 12/22,수 12/23,목 12/24,금 12/25" \
      --item "[월] 순천시청 기간제 2명|접수 12/21~12/23|월 266만원" \
      --item "[수] 포스코 생산직|마감 12/23|채용 시 마감" \
      --out images/weekend/2026-12-20-jobs.png

JSON 스키마 (모든 필드 선택, items만 필수):
{
  "mode": "editorial" | "calendar",
  "title": "이번 주 축제 모음",
  "subtitle": "순천·광양·여수 주말 가볼만한 곳·행사 정리",
  "kicker": "WEEKEND PLANNER",          # calendar 상단 영문 킥커
  "edition": "주말 특집판",              # editorial 마스트헤드
  "date": "2026-12-19",                  # 발행일(자동으로 '2026.12.19 (금)' 표기)
  "columns": ["월 12/21", "화 12/22", "수 12/23", "목 12/24", "금 12/25"],  # calendar 열(2~6열 자유)
  "footer": "자세한 내용은 아래 본문을 확인하세요",
  "items": [
    {"tag": "금", "label": "12/19(금)", "title": "...", "desc": "...", "meta": "..."}
  ]
}

CLI `--item` 형식: `"[태그] 제목|설명|메타"` — 태그는 editorial에서 날짜 라벨,
calendar에서 열(금/토/일 등) 지정에 쓰인다. 태그가 없으면 앞에서부터 채운다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date as _date, timedelta
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

W = H = 1080

# ── 시안 1 (editorial) 팔레트 ───────────────────────────────
CREAM = (0xF6, 0xF1, 0xE7)
INK = (0x1C, 0x19, 0x17)
ACCENT = (0x9A, 0x34, 0x12)
MUTED = (0x57, 0x4F, 0x45)
HAIR = (0xD9, 0xCF, 0xBC)
FOOT_TEXT = (0xF6, 0xF1, 0xE7)

# ── 시안 3 (calendar) 팔레트 ────────────────────────────────
DIARY_BG = (0xEF, 0xEC, 0xE6)
PAPER = (0xFF, 0xFF, 0xFF)
PAPER_SHADOW = (0xDE, 0xD9, 0xD0)
CARD_SHADOW = (0xEC, 0xE7, 0xDD)
CARD_BORDER = (0xE7, 0xE2, 0xD7)
TAPE = (0xFD, 0xE6, 0x8A)
RING = (0xB8, 0xB0, 0xA4)
DAY_COLORS = [(0xEA, 0x58, 0x0C), (0x25, 0x63, 0xEB), (0x05, 0x96, 0x69)]
GREY = (0x6B, 0x72, 0x80)

FONT_DIR = os.environ.get("SUNGWANG_FONT_DIR", "")


def _cands(serif: bool) -> list[str]:
    names = ("NotoSerifCJKkr-Regular.ttf",) if serif else ("NotoSansCJKkr-Regular.ttf",)
    paths = [os.path.join(FONT_DIR, n) for n in names] if FONT_DIR else []
    if serif:
        paths += [
            "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSerifCJKkr-Regular.otf",
            "/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        ]
    else:
        paths += [
            "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Regular.otf",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        ]
    return paths


@lru_cache(maxsize=None)
def F(size: int, serif: bool = False):
    size = max(int(size), 8)
    for path in _cands(serif):
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    raise SystemExit(
        "한글 폰트를 찾지 못했습니다. Noto Sans/Serif CJK KR(.ttf)를 설치하거나 "
        "SUNGWANG_FONT_DIR 환경변수로 폰트 폴더를 지정하세요."
    )


# ── 텍스트 유틸 ─────────────────────────────────────────────
def put(d, xy, s, font, fill, bold=False, anchor=None, align="left", spacing=6):
    """굵은 글꼴이 없는 환경이라 stroke로 합성 굵기를 준다."""
    d.multiline_text(
        xy, s, font=font, fill=fill, anchor=anchor, align=align, spacing=spacing,
        stroke_width=max(1, font.size // 26) if bold else 0, stroke_fill=fill,
    )


def wrap(d, text, font, max_w, max_lines=None) -> list[str]:
    """폭에 맞춰 줄바꿈(한국어는 글자 단위 분할 허용). max_lines 초과분은 …로 자른다."""
    text = " ".join((text or "").split())
    if not text:
        return []
    lines: list[str] = []
    cur = ""
    for word in text.split(" "):
        cand = word if not cur else cur + " " + word
        if d.textlength(cand, font=font) <= max_w:
            cur = cand
            continue
        if cur:
            lines.append(cur)
            cur = ""
        while len(word) > 1 and d.textlength(word, font=font) > max_w:
            k = len(word)
            while k > 1 and d.textlength(word[:k], font=font) > max_w:
                k -= 1
            lines.append(word[:k])
            word = word[k:]
        cur = word
    if cur:
        lines.append(cur)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        last, ell = lines[-1], "…"
        while len(last) > 1 and d.textlength(last + ell, font=font) > max_w:
            last = last[:-1]
        lines[-1] = last.rstrip(" ,·") + ell
    return lines


_WD = "월화수목금토일"


def fmt_date(s: str) -> str:
    """'2026-12-19' → '2026.12.19 (금)'"""
    try:
        y, m, dd = (int(x) for x in str(s).replace(".", "-").split("-")[:3])
        return f"{y}.{m:02d}.{dd:02d} ({_WD[_date(y, m, dd).weekday()]})"
    except Exception:
        return str(s)


def parse_date(s: str):
    try:
        y, m, dd = (int(x) for x in str(s).replace(".", "-").split("-")[:3])
        return _date(y, m, dd)
    except Exception:
        return None


def parse_item(raw: str) -> dict:
    tag, s = None, raw.strip()
    if s.startswith("["):
        i = s.find("]")
        if i > 0:
            tag, s = s[1:i].strip(), s[i + 1:].strip()
    parts = [p.strip() for p in s.split("|")]
    it = {"title": parts[0]}
    if len(parts) > 1 and parts[1]:
        it["desc"] = parts[1]
    if len(parts) > 2 and parts[2]:
        it["meta"] = parts[2]
    if tag:
        it["tag"] = tag
        it["label"] = tag
    return it


def normalize(item) -> dict:
    if isinstance(item, str):
        return parse_item(item)
    return dict(item)


def balanced_split(heights: list[float], gap: float) -> int:
    """두 단 높이를 가장 고르게 나누는 분할 인덱스(앞 단에 들어갈 개수)."""
    best_i, best_diff = len(heights), None
    for i in range(len(heights) + 1):
        h1 = sum(heights[:i]) + gap * max(i - 1, 0)
        h2 = sum(heights[i:]) + gap * max(len(heights) - i - 1, 0)
        diff = abs(h1 - h2)
        if best_diff is None or diff < best_diff:
            best_diff, best_i = diff, i
    return best_i


# ── 시안 1 · editorial ─────────────────────────────────────
def render_editorial(spec: dict, out_path: str) -> None:
    title = spec.get("title") or "주말 모음"
    subtitle = spec.get("subtitle") or ""
    edition = spec.get("edition") or "주말 특집판"
    footer = spec.get("footer") or "자세한 내용은 아래 본문을 확인하세요"
    items = [normalize(i) for i in (spec.get("items") or []) if normalize(i).get("title")]
    if not items:
        raise SystemExit("items가 비어 있습니다.")

    M = 56
    FOOT_H = 92
    div_gap = 44

    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)

    # 마스트헤드
    d.rectangle([M, 50, W - M, 53], fill=INK)
    brand_f = F(34, serif=True)
    d.text((M, 62), "순광 소식통", font=brand_f, fill=INK)
    bw = d.textlength("순광 소식통", font=brand_f)
    d.text((M + bw + 14, 74), f"· {edition}", font=F(23, serif=True), fill=ACCENT)
    dl = fmt_date(spec["date"]) if spec.get("date") else ""
    if dl:
        df = F(22)
        d.text((W - M - d.textlength(dl, font=df), 70), dl, font=df, fill=MUTED)
    d.rectangle([M, 108, W - M, 110], fill=INK)

    # 헤드라인
    max_w = W - M * 2
    y = 132
    hf, hlines = F(40, serif=True), wrap(d, title, F(40, serif=True), max_w, 2)
    for size in range(76, 39, -2):
        f = F(size, serif=True)
        lines = wrap(d, title, f, max_w, max_lines=2)
        if lines and len(lines) <= 2 and not lines[-1].endswith("…"):
            hf, hlines = f, lines
            break
    for ln in hlines:
        d.text(((W - d.textlength(ln, font=hf)) / 2, y), ln, font=hf, fill=INK)
        y += int(hf.size * 1.28)

    # 부제
    if subtitle:
        y += 16
        sf = F(26)
        for ln in wrap(d, subtitle, sf, max_w, 2):
            d.text(((W - d.textlength(ln, font=sf)) / 2, y), ln, font=sf, fill=MUTED)
            y += int(26 * 1.5)

    # 굵은 구분선
    y += 16
    d.rectangle([M, y, W - M, y + 4], fill=INK)
    col_top = y + 4 + 26

    # 아래 흑백 안내 박스
    box_top = H - M - FOOT_H
    col_bottom = box_top - 26

    col_w = (W - 2 * M - div_gap) // 2
    xs = [M, M + col_w + div_gap]
    avail = col_bottom - col_top

    def build(scale: float, desc_lines: int):
        sizes = (max(int(30 * scale), 18), max(int(23 * scale), 15),
                 max(int(21 * scale), 13), max(int(19 * scale), 12))
        t_sz, d_sz, l_sz, m_sz = sizes
        blocks, heights = [], []
        for it in items:
            label = (it.get("label") or it.get("tag") or "").strip()
            lb = wrap(d, label, F(l_sz), col_w, 1) if label else []
            tl = wrap(d, it["title"], F(t_sz), col_w, 2)
            ds = wrap(d, it.get("desc", ""), F(d_sz), col_w, desc_lines) if it.get("desc") else []
            mt = wrap(d, it.get("meta", ""), F(m_sz), col_w, 1) if it.get("meta") else []
            h = 0
            if lb:
                h += int(l_sz * 1.45) + 4
            h += len(tl) * int(t_sz * 1.32)
            if ds:
                h += 8 + len(ds) * int(d_sz * 1.44)
            if mt:
                h += 6 + int(m_sz * 1.4)
            blocks.append((lb, tl, ds, mt))
            heights.append(h)
        gap = 26 * scale
        return sizes, blocks, heights, gap

    chosen = None
    for scale in [1.2 - 0.05 * k for k in range(14)]:  # 여백이 남으면 글자를 키우고, 넘치면 줄인다
        desc_lines = 3 if scale > 0.72 else 2
        sizes, blocks, heights, gap = build(scale, desc_lines)
        idx = balanced_split(heights, gap)
        idx = min(max(idx, 1), len(items) - 1) if len(items) > 1 else idx
        h1 = sum(heights[:idx]) + gap * max(idx - 1, 0)
        h2 = sum(heights[idx:]) + gap * max(len(heights) - idx - 1, 0)
        chosen = (scale, sizes, blocks, heights, gap, idx, max(h1, h2))
        if max(h1, h2) <= avail:
            break
    if chosen is None:
        raise SystemExit("레이아웃을 계산하지 못했습니다.")

    scale, sizes, blocks, heights, gap, idx, need = chosen
    if need > avail:
        print(f"[warn] 본문이 칼럼 높이를 {need - avail:.0f}px 넘습니다 — 잘라서 그립니다.",
              file=sys.stderr)
    elif scale < 0.7:
        print(f"[warn] 항목이 많아 본문 글자가 작습니다(scale={scale:.2f}) — 6건 이하 권장.",
              file=sys.stderr)
    t_sz, d_sz, l_sz, m_sz = sizes

    # 2단 칼럼 + 가운데 구분선
    d.rectangle([M + col_w + div_gap // 2 - 1, col_top, M + col_w + div_gap // 2 + 1,
                 col_bottom], fill=INK)

    for ci, chunk in enumerate((range(0, idx), range(idx, len(items)))):
        cx, cy = xs[ci], col_top
        for n, i in enumerate(chunk):
            if cy >= col_bottom:
                break
            lb, tl, ds, mt = blocks[i]
            if lb:
                put(d, (cx, cy), lb[0], F(l_sz), ACCENT, bold=True)
                cy += int(l_sz * 1.45) + 4
            tf = F(t_sz)
            for ln in tl:
                if cy + int(t_sz * 1.32) > col_bottom:
                    break
                put(d, (cx, cy), ln, tf, INK, bold=True)
                cy += int(t_sz * 1.32)
            if ds:
                cy += 8
                df = F(d_sz)
                for ln in ds:
                    if cy + int(d_sz * 1.44) > col_bottom:
                        break
                    d.text((cx, cy), ln, font=df, fill=MUTED)
                    cy += int(d_sz * 1.44)
            if mt:
                cy += 6
                d.text((cx, cy), mt[0], font=F(m_sz), fill=ACCENT)
                cy += int(m_sz * 1.4)
            cy += gap
            if n < len(list(chunk)) - 1 and cy - gap * 0.4 < col_bottom:
                ly = cy - gap * 0.45
                d.rectangle([cx, ly, cx + col_w, ly + 1], fill=HAIR)

    # 하단 흑백 안내 박스
    d.rectangle([M, box_top, W - M, box_top + FOOT_H], fill=INK)
    d.rectangle([M, box_top, M + 6, box_top + FOOT_H], fill=ACCENT)
    put(d, (M + 26, box_top + 26), "순광 소식통 · 주말 특집판", F(22), FOOT_TEXT, bold=True)
    ff = F(19)
    d.text((M + 26, box_top + 58), footer, font=ff, fill=(0xC9, 0xBF, 0xAE))

    save(img, out_path)


# ── 시안 3 · calendar ──────────────────────────────────────
def _tape(img, cx, cy, angle=-3.0, width=104):
    tw, th = max(int(width), 60), 25
    layer = Image.new("RGBA", (tw + 64, th + 64), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rectangle([32, 32, 32 + tw, 32 + th], fill=TAPE + (232,))
    layer = layer.rotate(angle, resample=Image.BICUBIC, expand=False)
    img.paste(layer, (int(cx - layer.width / 2), int(cy - 34)), layer)


def render_calendar(spec: dict, out_path: str) -> None:
    title = spec.get("title") or "주말 모음"
    subtitle = spec.get("subtitle") or ""
    kicker = spec.get("kicker") or "WEEKEND PLANNER"
    footer = spec.get("footer") or "자세한 내용은 아래 본문을 확인하세요"
    items = [normalize(i) for i in (spec.get("items") or []) if normalize(i).get("title")]
    if not items:
        raise SystemExit("items가 비어 있습니다.")

    base = parse_date(spec["date"]) if spec.get("date") else None
    raw_cols = spec.get("columns") or []
    labels: list[str] = []
    for c in raw_cols:
        lb = c.get("label") if isinstance(c, dict) else str(c)
        if lb is not None and str(lb).strip():
            labels.append(str(lb).strip())
    if not labels:
        if base is not None:  # 날짜만 주면 그날부터 3일
            labels = [f"{_WD[(base + timedelta(days=k)).weekday()]} "
                      f"{(base + timedelta(days=k)).month}/{(base + timedelta(days=k)).day}"
                      for k in range(3)]
        else:
            labels = ["금", "토", "일"]
    n_col = max(2, min(len(labels), 6))
    labels = labels[:n_col]

    img = Image.new("RGB", (W, H), DIARY_BG)
    d = ImageDraw.Draw(img)

    # 종이 시트 + 그림자
    sheet = [44, 62, W - 44, H - 44]
    d.rounded_rectangle([sheet[0] + 8, sheet[1] + 10, sheet[2] + 8, sheet[3] + 10],
                        radius=8, fill=PAPER_SHADOW)
    d.rounded_rectangle(sheet, radius=8, fill=PAPER)

    # 상단 링 바인더
    n_rings = 9
    span = sheet[2] - sheet[0] - 120
    for i in range(n_rings):
        cx = sheet[0] + 60 + span * i / (n_rings - 1)
        cy = sheet[1] + 2
        d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], outline=RING, width=5)
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=DIARY_BG)

    x0, x1 = sheet[0] + 44, sheet[2] - 44
    inner_w = x1 - x0

    # 헤더
    y = sheet[1] + 48
    put(d, (x0, y), kicker, F(20), DAY_COLORS[0], bold=True)
    y += 30
    tf, tlines = F(38, serif=True), wrap(d, title, F(38, serif=True), inner_w, 2)
    for size in range(56, 33, -2):
        f = F(size, serif=True)
        lines = wrap(d, title, f, inner_w, 2)
        if lines and len(lines) <= 2 and not lines[-1].endswith("…"):
            tf, tlines = f, lines
            break
    for ln in tlines:
        d.text((x0, y), ln, font=tf, fill=INK, stroke_width=max(1, tf.size // 30),
               stroke_fill=INK)
        y += int(tf.size * 1.26)
    if subtitle:
        y += 10
        sf = F(24)
        for ln in wrap(d, subtitle, sf, inner_w, 2):
            d.text((x0, y), ln, font=sf, fill=GREY)
            y += int(24 * 1.45)
    y += 16
    for k in range(0, int(inner_w), 18):  # 점선
        d.rectangle([x0 + k, y, x0 + min(k + 9, inner_w), y + 2], fill=CARD_BORDER)

    col_top = y + 18
    footer_y = sheet[3] - 46
    avail = footer_y - 30 - col_top
    pill_h = 50 if n_col <= 3 else 44
    cards_avail = avail - (pill_h + 16)

    gap = 18 if n_col <= 3 else (14 if n_col == 4 else 10)
    col_w = (inner_w - gap * (n_col - 1)) // n_col
    xs = [x0 + (col_w + gap) * k for k in range(n_col)]

    # 열 배정: 태그(요일/열 이름) 우선, 없으면 가장 빈 열
    buckets: list[list[dict]] = [[] for _ in range(n_col)]
    for it in items:
        tag = (it.get("tag") or it.get("day") or it.get("label") or "").strip()
        idx = None
        if tag:
            for ch in tag:  # '월'·'12/22(월)' 둘 다 허용
                if ch not in _WD:
                    continue
                for k, lb in enumerate(labels):
                    if ch in lb:
                        idx = k
                        break
                if idx is not None:
                    break
        if idx is None:
            idx = min(range(n_col), key=lambda k: len(buckets[k]))
        buckets[idx].append(it)

    def build(scale: float):
        narrow = n_col >= 4
        t_sz = max(int((21 if narrow else 23) * scale), 13)
        d_sz = max(int((18 if narrow else 20) * scale), 11)
        m_sz = max(int((16 if narrow else 19) * scale), 11)
        pad = 11 if n_col >= 5 else (13 if narrow else 16)
        title_lines = 4 if narrow else 3
        desc_lines = 3 if narrow else 4
        cards, heights = [], []
        inner_card_w = col_w - pad * 2
        for b in buckets:
            bc, bh = [], []
            for it in b:
                tl = wrap(d, it["title"], F(t_sz), inner_card_w, title_lines)
                dl = (wrap(d, it.get("desc", ""), F(d_sz), inner_card_w, desc_lines)
                      if it.get("desc") else [])
                ml = (wrap(d, it.get("meta", ""), F(m_sz), inner_card_w, 2)
                      if it.get("meta") else [])
                h = 32 + len(tl) * int(t_sz * 1.34)
                if dl:
                    h += 6 + len(dl) * int(d_sz * 1.44)
                if ml:
                    h += 6 + len(ml) * int(m_sz * 1.42)
                h += pad
                bc.append((tl, dl, ml))
                bh.append(h)
            cards.append(bc)
            heights.append(bh)
        return (t_sz, d_sz, m_sz, pad), cards, heights

    def plan_blocks(hs):
        """열마다 카드 높이를 같은 블록으로 맞춘다. 내용이 넘치면 ok=False."""
        blocks, ok = [], True
        for h in hs:
            n = len(h)
            if n == 0:
                blocks.append(0)
                continue
            mc = max(h)
            evenly = (cards_avail - 10 * max(n - 1, 0)) / n
            if mc > evenly:  # 카드 내용이 이미 칸보다 큼 → 글자를 더 줄여야 한다
                ok = False
                blocks.append(mc)
            else:
                blocks.append(min(int(mc + 90), int(evenly)))
        return blocks, ok

    chosen = None
    for scale in [1.35 - 0.05 * k for k in range(17)]:  # 여백이 남으면 글자를 키워 채운다
        sizes, cards, heights = build(scale)
        blocks, ok = plan_blocks(heights)
        chosen = (sizes, cards, heights, blocks, ok)
        if ok:
            break
    sizes, cards, heights, blocks, ok = chosen
    if os.environ.get("SUNGWANG_DEBUG"):
        print(f"[debug] col_top={col_top} cards_avail={cards_avail:.0f} sizes={sizes} "
              f"blocks={blocks} buckets={[len(b) for b in buckets]} ok={ok}", file=sys.stderr)
    if not ok:
        print("[warn] 항목이 많아 카드가 열을 넘칩니다 — 항목 수를 줄이거나 열을 늘리세요.",
              file=sys.stderr)
    elif sizes[0] < 16:
        print(f"[warn] 항목이 많아 글자가 작습니다(title={sizes[0]}px) — 10건 이하 권장.",
              file=sys.stderr)
    t_sz, d_sz, m_sz, pad = sizes

    for k in range(n_col):
        color = DAY_COLORS[k % 3]
        # 요일·마감 구간 헤더
        d.rounded_rectangle([xs[k], col_top, xs[k] + col_w, col_top + pill_h],
                            radius=12, fill=color)
        lf = F(25 if n_col <= 3 else 21)
        while lf.size > 13 and d.textlength(labels[k], font=lf) > col_w - 14:
            lf = F(lf.size - 1)
        put(d, (xs[k] + col_w / 2, col_top + pill_h / 2), labels[k], lf, PAPER, bold=True,
            anchor="mm")

        cy = col_top + pill_h + 16
        if not buckets[k]:
            f = F(19)
            d.text((xs[k] + col_w / 2 - d.textlength("소식 없음", font=f) / 2, cy + 10),
                   "소식 없음", font=f, fill=(0xB9, 0xB2, 0xA6))
        for ci, (tl, dl, ml) in enumerate(cards[k]):
            ch = blocks[k]
            if cy + ch > footer_y - 10:
                break
            d.rounded_rectangle([xs[k] + 3, cy + 4, xs[k] + col_w + 3, cy + ch + 4],
                                radius=10, fill=CARD_SHADOW)
            d.rounded_rectangle([xs[k], cy, xs[k] + col_w, cy + ch], radius=10,
                                fill=PAPER, outline=CARD_BORDER, width=2)
            _tape(img, xs[k] + col_w / 2, cy, angle=-3.0 + 2.5 * (ci % 2),
                  width=min(104, col_w - 26))
            # 카드 안에서 글자를 세로 가운데로
            body_h = len(tl) * int(t_sz * 1.34)
            if dl:
                body_h += 6 + len(dl) * int(d_sz * 1.44)
            if ml:
                body_h += 6 + len(ml) * int(m_sz * 1.42)
            ty = cy + 34 + max(0, (ch - 34 - pad - body_h) // 3)
            tf = F(t_sz)
            for ln in tl:
                put(d, (xs[k] + pad, ty), ln, tf, INK, bold=True)
                ty += int(t_sz * 1.34)
            if dl:
                ty += 6
                df = F(d_sz)
                for ln in dl:
                    d.text((xs[k] + pad, ty), ln, font=df, fill=GREY)
                    ty += int(d_sz * 1.44)
            if ml:
                ty += 6
                mf = F(m_sz)
                for ln in ml:
                    d.text((xs[k] + pad, ty), ln, font=mf, fill=color)
                    ty += int(m_sz * 1.42)
            cy += ch + 10

    # 시트 하단 푸터
    d.rectangle([x0, footer_y - 12, x1, footer_y - 11], fill=CARD_BORDER)
    ff = F(19)
    line = f"순광 소식통 · {footer}"
    d.text((x0, footer_y + 2), line, font=ff, fill=(0x9A, 0x92, 0x86))
    if base is not None:
        dl2 = fmt_date(spec["date"])
        d.text((x1 - d.textlength(dl2, font=ff), footer_y + 2), dl2, font=ff,
               fill=(0x9A, 0x92, 0x86))

    save(img, out_path)


def save(img, out_path: str) -> None:
    if img.size != (W, H):
        img = img.resize((W, H))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    img.convert("RGB").save(out_path, "PNG", optimize=True)
    print(out_path)


# ── CLI ───────────────────────────────────────────────────
def build_spec(args) -> tuple[dict, str]:
    spec: dict = {}
    if args.json:
        with open(args.json, encoding="utf-8") as fh:
            spec = json.load(fh)
    for key in ("title", "subtitle", "kicker", "edition", "date", "footer"):
        val = getattr(args, key, None)
        if val:
            spec[key] = val
    if args.columns:
        spec["columns"] = [c.strip() for c in args.columns.split(",") if c.strip()]
    if args.item:
        spec["items"] = [parse_item(x) for x in args.item]
    spec["items"] = spec.get("items") or []
    mode = (args.mode or spec.get("mode") or "editorial").lower()
    if mode not in ("editorial", "calendar"):
        raise SystemExit("--mode 은 editorial 또는 calendar 입니다.")
    out = args.out or spec.get("out")
    if not out:
        raise SystemExit("--out (출력 PNG 경로)이 필요합니다.")
    return spec, out


def main() -> None:
    ap = argparse.ArgumentParser(description="순광 소식통 주말 모음 인포그래픽 생성")
    ap.add_argument("--mode", choices=["editorial", "calendar"], help="editorial(시안1) | calendar(시안3)")
    ap.add_argument("--json", help="입력 JSON 파일")
    ap.add_argument("--title")
    ap.add_argument("--subtitle")
    ap.add_argument("--kicker")
    ap.add_argument("--edition")
    ap.add_argument("--date", help="발행일 YYYY-MM-DD")
    ap.add_argument("--columns", help='calendar 열 이름, 쉼표 구분 예: "금 12/19,토 12/20,일 12/21"')
    ap.add_argument("--footer")
    ap.add_argument("--item", action="append", help='"[태그] 제목|설명|메타" (여러 번 사용)')
    ap.add_argument("--out", help="출력 PNG 경로")
    args = ap.parse_args()

    spec, out = build_spec(args)
    mode = args.mode or spec.get("mode") or "editorial"
    if mode == "calendar":
        render_calendar(spec, out)
    else:
        render_editorial(spec, out)


if __name__ == "__main__":
    main()
