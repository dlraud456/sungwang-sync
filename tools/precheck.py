#!/usr/bin/env python3
"""순광 소식통 1단계 기계 린터 (0토큰 사전 검증).

GUIDE.md §5 체크리스트 중 기계 판정 가능한 항목과 중복 판정을 코드로 먼저 거른다.
FAIL이 있으면 게시하지 말고 보완한다. 통과한 건만 2단계 LLM 검수
(지역 적합성·문맥·어조)로 넘긴다.

문체 상시 규칙(GUIDE §3 「문체 상시 규칙」, 2026-12-17)은 모두 WARN으로 잡는다 —
해요체 3문장 연속(STYLE_ENDING_RUN)·금지 상투구(STYLE_STOCK_PHRASE)·피동 면책문
(STYLE_PASSIVE)·메타 예고 멘트(STYLE_META)·`A, B, 그리고 C` 병렬(STYLE_PARALLEL).
2026-12-17 고구마 점검 반영분도 WARN이다 — 행정어(STYLE_ADMIN_TERM)·완곡투
(STYLE_SOFT_ADVICE)·공장식/포괄 도입부(STYLE_FORMULA_INTRO)·기계적 복붙 마무리
(STOCK_CLOSING). `~합니다`·`~입니다` 혼용 자체는 잡지 않는다(옛 `~해요` 단일 어미 규칙은 폐기).

2026-12-18 벤치마킹 반영분(GUIDE §3 문체 상시 규칙 2항·§5-13) — 정보 글 첫 3줄
결론 요약은 SUMMARY_3LINES(WARN)으로 잡고, `🙋 동네 Q&A` 질문 글은 정보 글이
아니라 출처 줄 검사(SOURCE_MISSING)에서 제외한다.

사용법:
  python3 tools/precheck.py                 # 미게시 초안 전체
  python3 tools/precheck.py --ids 541,542   # id 끝자리/전체 id 지정
  python3 tools/precheck.py --all           # 전체 (과거 글 점검용, 마감 검사는 생략)
종료 코드: FAIL 있으면 1, 없으면 0.
"""
import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
WEEKDAYS = "월화수목금토일"

# 금지·제외 패턴 (GUIDE §2·§4·§5)
FARM_PATTERNS = ["농업용 미생물", "영농 자재", "농기계 보조", "농기계 지원", "비료 지원",
                 "종자 보조", "종자 지원", "축산 방역", "사료 지원", "전업 농어업인"]
PRIVATE_FACILITY = ["어린이집", "요양원", "복지관", "지역아동센터", "주간보호센터"]
PROMO_PATTERNS = ["시장 동정", "군수 동정", "치적", "준공식", "수상", "기탁", "최종 합격자 발표"]
ACCIDENT_WORDS = ["사망", "사고", "부고", "재난", "주의보", "특보"]
YEOSU_EXEMPT_BOARDS = {"마트·할인·생활혜택", "공공일자리·교육", "대기업·공기업"}
# 근교(타 시도) 예외는 동네 축제·영화·신규오픈 게시판에만 (GUIDE §2 타 권역 수집 금지 · §4 ⑥)
NEARBY_CITY_WORDS = ["진주", "남원", "구례", "하동", "고흥", "사천", "남해", "보성", "벌교"]
NEARBY_OK_BOARDS = {"동네 축제·영화·신규오픈"}
# 기계적 복붙 마무리 (GUIDE §3 본문 서식·말투 4원칙 3항 · 2026-12-17 고구마 점검 반영)
STOCK_CLOSINGS = ["어떠세요? 도움이 되셨다면", "좋아요로 알려주세요"]
STOCK_CLOSING_PATTERNS = [
    r"어떠세요\??\s*도움이 되셨다면",
    r"도움이 되셨다면\s*좋아요\s*공감",
    r"어느 걸 먼저 챙기실 계획인가요",
    r"(?:계시면|있으시면|되시면)\s*알려\s*주세요",
]
# 행정어 → 생활어 치환 (GUIDE §3 4원칙 2항 · 2026-12-17 고구마 점검 반영) — WARN
ADMIN_TERM_PATTERNS = [
    ("주민등록상 주소", r"주민등록상\s*주소"),
    ("현장근무에 지장이 없는", r"현장\s*근무에\s*지장이\s*없"),
    ("전자우편", r"전자\s*우편"),
    ("도서 지역", r"도서\s*지역"),
    ("관내 위탁의료기관", r"관내\s*위탁\s*의료기관"),
    ("유경험자 우대", r"유경험자"),
]
# 완곡투 금지 (GUIDE §3 문체 상시 규칙 4항 · 2026-12-17 고구마 점검 반영) — WARN
SOFT_ADVICE_PATTERNS = [
    ("살펴보는 게 좋거든요", r"살펴보\S*\s*(?:게|것이)\s*좋거든요"),
    ("권해드려요", r"권해\s*드려요|권해\s*드립니다"),
]
# 공장식·포괄 도입부 (GUIDE §3 문체 상시 규칙 2항 · 2026-12-17 고구마 점검 반영) — WARN, 첫 줄에서만 잡음
FORMULA_INTRO_PATTERNS = [
    ("~라면 꼭 확인해 두세요", r"(?:라면|다면)\s*꼭\s*확인해\s*(?:두|보)세요"),
    ("고민 많으시죠", r"고민\s*많으시죠"),
    ("궁금해지죠", r"궁금해지죠"),
    ("고개를 갸웃", r"고개를\s*갸웃"),
]
OLD_QNA_MARK = "수다방]에 편하게"

# 첫 3줄 결론 요약 (GUIDE §3 문체 상시 규칙 2항 · 2026-12-18 벤치마킹 채택안 5) — WARN
# 대상·금액·마감 중 2개 이상이 본문 첫 3줄에 있어야 한다.
INFO_BOARDS = {"지원금·복지", "공공일자리·교육", "대기업·공기업", "동네 알바·단기"}
QNA_BOARDS = {"동네 Q&A"}
SUMMARY_DATE = re.compile(
    r"\d{1,2}\s*/\s*\d{1,2}|\d{1,2}\.\s*\d{1,2}|마감|까지|접수|오늘|내일|선착순"
)
SUMMARY_MONEY = re.compile(r"\d[\d,]*\s*(?:만\s*원|천\s*원|원)|시급|일급|월급|연봉|급여|수당")
SUMMARY_TARGET = re.compile(
    r"대상|가구|세대|명|나이|학년|주민|근로|사업자|아이|자녀|어르신|청년|학생|주부|장애|보호자|부모"
    r"|뽑|모집|채용|신청"
)
# 요약 판정에서 필드 줄(📅·✅·💰·📍·👉)은 문장이 아니므로 첫 문장 판정에서 건너뛴다
FIELD_PREFIX = re.compile(r"^\s*[📅✅💰📍👉]")

# 문체 상시 규칙 (GUIDE §3 「문체 상시 규칙」 · 2026-12-17 사용자 확정) — 모두 WARN
# 옛 `~해요` 단일 어미 규칙은 폐기됐으므로 `~합니다`·`~입니다` 혼용 자체는 잡지 않는다.
BANNED_PHRASES = ["편이 좋아요", "편이 안전해요", "하는 것도 방법이에요", "라는 이유만으로",
                  "경우에 해당해요", "때 의미가 있어요", "진행하고 있어요", "도움이 될 거예요"]
PASSIVE_PATTERNS = ["안내되고 있", "알려져 있", "확인되지 않았", "되어집니다", "여겨집니다"]
META_PATTERNS = ["살펴볼게요", "살펴보겠습니다", "먼저 볼 세 가지", "결론은 하나",
                 "가장 중요한 대목", "정리해 봤어요", "아래에서 정리", "정리해 보면"]
# 해요체 단조 판정: 문장이 예요/어요/해요로 끝나면 같은 어미, 거든요·죠·격식체·의문문이면 리듬이 바뀜
MONO_END = ("예요", "이에요", "어요", "아요", "해요", "여요", "되요", "줘요", "할게요", "래요")
BREAK_END = ("거든요", "죠", "지요", "네요", "는데요", "습니다", "입니다", "ㅂ니다", "입니다")
# 항목 머리(이모지·불릿)로 시작하는 줄은 필드 나열이라 어미 리듬 판정에서 제외
FIELD_LINE = re.compile(r"^\s*(?:[-•▶※]|[①-⑩]|[📅✅💰📍👉📌⚠🛒🏪🎉📰👋💼🏭🧑💼🙋📸💡🔎])")
# 빈 줄 규칙 (GUIDE §3 4원칙 4항 · 2026-12-22 추가) — WARN
# 이모지 항목 줄·지역 소제목·항목 줄 앞에는 빈 줄 1칸. 첫 줄은 예외.
# 고정 하단 👉 줄은 GUIDE가 '👉 앞에서 줄바꿈'(빈 줄 아님)으로 정해 예외.
BLANK_BEFORE = re.compile(r"^\s*(?:[📅✅💰📍👉]|\[(?:순천|광양|여수)\]|-\s)")


def blank_line_hits(body: str) -> list:
    """빈 줄 없이 붙은 항목 줄 목록을 돌려준다."""
    hits, seen_content = [], False
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        if seen_content and BLANK_BEFORE.match(line) and lines[i - 1].strip():
            if "👉" in line and "헷갈리시면" in lines[i - 1]:
                pass  # 고정 하단은 빈 줄 없이 줄바꿈만
            else:
                hits.append(line.strip()[:40])
        seen_content = True
    return hits


def norm_text(s: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]+", " ", (s or "").lower()).strip()


def ending_runs(body: str) -> list:
    """해요체(`~예요/~어요/~해요`)가 3문장 이상 연속된 구간을 찾는다."""
    runs, run = [], []
    for line in body.splitlines():
        if not line.strip() or FIELD_LINE.match(line):
            run = []
            continue
        for sent in re.split(r"(?<=[.!?])\s+", line.strip()):
            s = sent.strip()
            if len(s) < 6:
                continue
            if s.endswith(("?", "!")):
                run = []
                continue
            core = s.rstrip(".~ ").strip()
            if core.endswith(BREAK_END):
                run = []
            elif core.endswith(MONO_END):
                run.append(s)
                if len(run) == 3:
                    runs.append(run[:])
            else:
                run = []
    return runs


def opening_text(body: str, lines: int = 3) -> str:
    """본문 첫 비어 있지 않은 줄(lines개)만 묶는다 — 도입부 패턴 검사용."""
    picked = [ln.strip() for ln in body.splitlines() if ln.strip()]
    return "\n".join(picked[:lines])


def tokens(s: str) -> set:
    return {t for t in norm_text(s).split() if len(t) >= 2}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# 추적 파라미터는 공고 구분과 무관하므로 정규화에서 제거한다.
TRACKING_PARAMS = {"fbclid", "gclid", "dclid", "msclkid", "igshid", "mc_cid",
                   "mc_eid", "_ga", "ref", "referrer", "source"}
# 공고를 구분하는 핵심 식별자. no·mid처럼 여러 공고가 공유하는 값은 제외한다
# (굿잡광양 no=58, 광양 고시 mid= 오탐 사례). parse_qsl이 ?/& 경계를 보장한다.
ID_KEYS = {"idx", "seq", "list_no", "nttSn", "wantedAuthNo", "cvlCrSn",
           "wntdCertNo", "idxno"}


def _norm_host(host: str) -> str:
    host = (host or "").lower()
    for prefix in ("www.", "m."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    return host


def norm_url(u: str) -> str:
    """URL 정규화: 프로토콜·www/m.·끝 슬래시·fragment 통일, 추적/빈 파라미터
    제거, 나머지 쿼리는 키 기준 정렬(순서 달라도 동일). 값 대소문자는
    wantedAuthNo 같은 식별자 구분을 위해 유지한다."""
    u = (u or "").strip()
    if not u:
        return ""
    if "://" not in u:
        u = "https://" + u
    parts = urlsplit(u)
    host = _norm_host(parts.hostname or "")
    path = re.sub(r"/+$", "", parts.path or "")
    pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if v != "" and k.lower() not in TRACKING_PARAMS
             and not k.lower().startswith("utm_")]
    pairs.sort(key=lambda kv: (kv[0], kv[1]))
    query = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in pairs)
    return host + path + (("?" + query) if query else "")


def extract_ids(u: str) -> set:
    """URL에서 (호스트, 식별자키, 값) 집합을 뽑는다. ?/& 경계는 parse_qsl이
    보장하므로 mid= 안의 id= 같은 부분 일치는 생기지 않는다."""
    u = (u or "").strip()
    if not u:
        return set()
    if "://" not in u:
        u = "https://" + u
    parts = urlsplit(u)
    host = _norm_host(parts.hostname or "")
    return {(host, k, v) for k, v in parse_qsl(parts.query)
            if k in ID_KEYS and v != ""}


def links_of(post: dict) -> list:
    """공식 링크와 url 필드를 모두 본다 (이력 파일마다 필드명이 다름)."""
    return [post.get(f) or "" for f in ("official_link", "url")
            if (post.get(f) or "").strip()]


def load_corpus(exclude_ids: set):
    """대조 대상 전체: latest + posted_history의 posts·posted·posted_ids 전부.

    옛 코드는 posts가 있으면 posted(391건)를 통째로 건너뛰어 장도 파크골프
    (idx=81365, posted에만 있음) 같은 재수집을 못 잡았다. 제목 없는 항목도
    링크·식별자 대조에는 쓰이므로 버리지 않는다."""
    corpus = []
    latest = json.loads((ROOT / "latest.json").read_text(encoding="utf-8"))
    for p in latest.get("posts", []):
        if p.get("id") not in exclude_ids:
            corpus.append(p)
    hist_path = ROOT / "posted_history.json"
    if hist_path.exists():
        hist = json.loads(hist_path.read_text(encoding="utf-8"))
        for key in ("posts", "posted"):
            for p in hist.get(key, []) or []:
                if isinstance(p, dict):
                    if p.get("id") not in exclude_ids:
                        corpus.append(p)
                elif isinstance(p, str) and p not in exclude_ids:
                    corpus.append({"id": p})
        for pid in hist.get("posted_ids", []) or []:
            if isinstance(pid, str) and pid not in exclude_ids:
                corpus.append({"id": pid})
    return corpus


def check_post(post: dict, corpus: list, today: datetime.date, check_deadline: bool):
    issues = []  # (severity, rule, message)
    title = post.get("title", "") or ""
    body = post.get("body", "") or ""
    board = (post.get("board", "") or "").replace("💼 ", "").replace("🙋 ", "")
    is_qna = board in QNA_BOARDS
    city = post.get("city", "") or ""
    source = post.get("source", "") or ""
    source_meta = post.get("source_meta") or {}
    is_instagram = "인스타" in source or (isinstance(source_meta, dict) and source_meta.get("platform") == "instagram")

    def fail(rule, msg):
        issues.append(("FAIL", rule, msg))

    def warn(rule, msg):
        issues.append(("WARN", rule, msg))

    # 제목 길이
    if len(title) > 50:
        fail("TITLE_LEN", f"제목 {len(title)}자 > 50자")

    # 제목 말머리 [금액/지역] (GUIDE §3, 2026-12-17 개정)
    # 금액이 본문 💰 줄에 있는데 제목이 [지역]만이면 경고한다.
    # 금액 미정·공고별 상이한 모음은 예외라 FAIL이 아닌 WARN으로 둔다.
    if board in {"지원금·복지", "공공일자리·교육", "대기업·공기업", "동네 알바·단기"} \
            and "모음" not in title:
        m_prefix = re.match(r"\[([^\]]+)\]", title)
        prefix = m_prefix.group(1) if m_prefix else ""
        has_amount_prefix = "/" in prefix and bool(re.search(r"\d.*원", prefix))
        money_text = " ".join(ln for ln in body.splitlines() if "💰" in ln)
        amounts = re.findall(r"\d[\d,]*\s*(?:만원|천원|원)", money_text)
        if amounts and not has_amount_prefix:
            warn("TITLE_AMOUNT_PREFIX",
                 f"본문에 금액({amounts[0]})이 있는데 제목이 [금액/지역] 형식이 아님: [{prefix}]")

    # 제목 마감일 vs 본문, 마감 경과
    m = re.search(r"\((\d{1,2})/(\d{1,2})\s*(마감|접수)\)", title)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        if check_deadline:
            year = today.year
            try:
                deadline = datetime.date(year, month, day)
            except ValueError:
                deadline = None
                fail("DATE_INVALID", f"제목 날짜 {month}/{day} 유효하지 않음")
            if deadline and deadline < today - datetime.timedelta(days=1):
                # 연말연초 경계: 내년 날짜면 통과
                if not (today.month == 12 and month == 1):
                    fail("DEADLINE_PAST", f"제목 마감일 {month}/{day} 경과")
        if f"{month}/{day}" not in body and f"{month:02d}.{day:02d}" not in body \
                and f"{month}.{day}" not in body and f"{month:02d}/{day:02d}" not in body:
            warn("TITLE_BODY_DATE", f"제목 날짜 {month}/{day}가 본문에서 안 보임")

    # 본문 URL (동네 알바 당근알바 링크만 예외)
    urls = [u for u in re.findall(r"https?://[^\s)]+", body)
            if "cafe.daangn.com" not in u]  # 카페 내부 게시글 링크는 허용 (§5-1)
    if urls and "동네 알바" not in board:
        fail("BODY_URL", f"본문에 URL {len(urls)}건: {urls[0][:60]}")
    if "band.us" in body or "instagram.com" in body:
        fail("BODY_URL", "밴드/인스타그램 링크 본문 포함")

    # 전화·개인정보 마스킹
    if re.search(r"\d{3,4}-\*{2,}-\d{4}", body):
        fail("PHONE_MASKED", "마스킹된 전화번호(****) 포함")
    if re.search(r"\b0\d{1,2}-\d{3,4}-\d{4}\b", body):
        fail("PHONE_HYPHEN", "하이픈 전화번호 표기 — 061)797-2846 형식으로 교체 필요")
    if re.search(r"\b010[- ]?\d{4}[- ]?\d{4}\b", body):
        fail("PHONE_MOBILE", "개인 휴대폰 번호로 보이는 표기 포함")
    if re.search(r"\b\d{3,6}-\d{2,6}-\d{4,7}\b", body):
        warn("ACCOUNT_LIKE", "계좌번호로 보이는 숫자열 포함 여부 확인")

    # 날짜 요일 병기 정확성
    for y, mo, d, wd in re.findall(r"(20\d{2})\.(\d{1,2})\.(\d{1,2})\(([월화수목금토일])\)", body):
        try:
            real = WEEKDAYS[datetime.date(int(y), int(mo), int(d)).weekday()]
        except ValueError:
            fail("DATE_INVALID", f"본문 날짜 {y}.{mo}.{d} 유효하지 않음")
            continue
        if real != wd:
            fail("WEEKDAY", f"{y}.{mo}.{d} 요일 표기 {wd} != 실제 {real}")
    period_lines = [ln for ln in body.splitlines() if "📅" in ln]
    for ln in period_lines:
        if re.search(r"20\d{2}\.\d{1,2}\.\d{1,2}(?![\d(])", ln):
            warn("WEEKDAY_MISSING", f"기간 날짜에 요일 병기 없음: {ln.strip()[:50]}")

    # 출처 줄
    if "출처:" not in body and "동네 알바" not in board and not is_instagram \
            and not is_qna:
        fail("SOURCE_MISSING", "출처: 줄 없음")

    # 고정 하단·마무리 문구 (경고 수준: 보완 가능)
    if board in {"지원금·복지", "공공일자리·교육", "대기업·공기업"}:
        if "지원 자격이나 서류 준비가 헷갈리시면" not in body:
            warn("FOOTER_MISSING", "고정 하단 2줄 없음")
    stock_hit = next((pat for pat in STOCK_CLOSINGS if pat in body), None)
    if stock_hit is None:
        for pat in STOCK_CLOSING_PATTERNS:
            m_close = re.search(pat, body)
            if m_close:
                stock_hit = m_close.group(0)[:30]
                break
    if stock_hit:
        warn("STOCK_CLOSING",
             f"기계적 복붙 마무리 문구: {stock_hit} — 글 내용에 맞는 1줄로 교체")

    # 본문 서식 (GUIDE §3 본문 서식·말투 4원칙 · 2026-12-17)
    if "**" in body:
        fail("MARKDOWN_BOLD",
             f"본문에 별표(**) {body.count('**')}곳 — 당근은 마크다운을 렌더링하지 않아 그대로 노출")
    if re.search(r"^\s{0,3}#{1,6}\s", body, re.M):
        fail("MARKDOWN_HEADING", "본문에 # 헤딩 표기 — 게시판에서 그대로 노출")
    if re.search(r"^\s*-{3,}\s*$", body, re.M):
        fail("MARKDOWN_RULE", "본문에 --- 구분선 — 게시판에서 그대로 노출")
    if OLD_QNA_MARK in body:
        fail("OLD_QNA_BOARD",
             "질문 안내가 옛 게시판 표기([📰 동네 뉴스·수다방]) — [🙋 동네 Q&A]로 교체")
    blank_hits = blank_line_hits(body)
    if blank_hits:
        warn("STYLE_BLANK_LINE",
             f"항목 줄 앞 빈 줄 없음 {len(blank_hits)}곳 — 1~2문장·항목마다 빈 줄 1칸"
             f"(§3 4원칙 4항): {blank_hits[0]}")

    # 문체 상시 규칙 (GUIDE §3 「문체 상시 규칙」 — WARN, 2단계 LLM 검수에서 판단)
    runs = ending_runs(body)
    if runs:
        warn("STYLE_ENDING_RUN",
             f"해요체 3문장 연속 {len(runs)}곳 — 문장 단위로 ~합니다/~거든요/~죠 섞기: "
             f"{runs[0][0][:30]}")
    hit_phrases = [p for p in BANNED_PHRASES if p in body]
    if hit_phrases:
        warn("STYLE_STOCK_PHRASE",
             f"금지 상투구 {len(hit_phrases)}종: {', '.join(hit_phrases[:3])} — 바로 권하는 말로 교체")
    hit_passive = [p for p in PASSIVE_PATTERNS if p in body]
    if hit_passive:
        warn("STYLE_PASSIVE",
             f"피동 면책문 의심: {', '.join(hit_passive[:2])} — 능동형 직설로 교체")
    hit_meta = [p for p in META_PATTERNS if p in body]
    if hit_meta:
        warn("STYLE_META", f"메타 예고·해설 멘트: {', '.join(hit_meta[:2])} — 지우고 본론부터")
    if re.search(r"\S+,\s*\S+,\s*그리고\s", body):
        warn("STYLE_PARALLEL", "`A, B, 그리고 C` 영어식 병렬 — 항목별 줄바꿈으로")

    # 2026-12-17 고구마 점검 반영분 (GUIDE §3 4원칙 2~3항·문체 상시 규칙 2·4항 — WARN)
    scan_text = title + "\n" + body
    hit_admin = [label for label, pat in ADMIN_TERM_PATTERNS if re.search(pat, scan_text)]
    if hit_admin:
        warn("STYLE_ADMIN_TERM",
             f"행정어 {len(hit_admin)}종: {', '.join(hit_admin[:3])} — 생활어로 치환(§3 4원칙 2항)")
    hit_soft = [label for label, pat in SOFT_ADVICE_PATTERNS if re.search(pat, body)]
    if hit_soft:
        warn("STYLE_SOFT_ADVICE",
             f"완곡투 {len(hit_soft)}종: {', '.join(hit_soft[:2])} — ~부터 확인해 보세요처럼 바로 권하기")
    head = opening_text(body)
    hit_intro = [label for label, pat in FORMULA_INTRO_PATTERNS if re.search(pat, head)]
    if hit_intro:
        warn("STYLE_FORMULA_INTRO",
             f"공장식·포괄 도입부: {', '.join(hit_intro[:2])} — 첫 1~2줄에 핵심 숫자·조건·대상 제시")
    # 첫 3줄 결론 요약 (GUIDE §3 문체 상시 규칙 2항 · §5-13) — WARN
    if board in INFO_BOARDS:
        lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        head3 = "\n".join(lines[:3])
        first_prose = next((ln for ln in lines if not FIELD_PREFIX.match(ln)), "")

        def summary_hits(text):
            return [
                ("마감", bool(SUMMARY_DATE.search(text))),
                ("금액·급여", bool(SUMMARY_MONEY.search(text))),
                ("대상", bool(SUMMARY_TARGET.search(text))),
            ]

        head_hits = summary_hits(head3)
        prose_hits = summary_hits(first_prose)
        if sum(ok for _, ok in head_hits) < 2 or not any(ok for _, ok in prose_hits):
            missing = [name for name, ok in head_hits if not ok]
            warn("SUMMARY_3LINES",
                 "첫 3줄 결론 요약 미검출"
                 f"({'·'.join(missing) or '첫 문장'} 빠짐) — 대상·금액·마감 3문장으로 시작")

    if board not in NEARBY_OK_BOARDS and city:
        near = [w for w in NEARBY_CITY_WORDS if w in city]
        if near:
            fail("OUT_OF_AREA",
                 f"타 권역({near[0]}) 글 — 근교는 🎉 축제·행사에만 허용(GUIDE §2 타 권역 수집 금지)")

    # 금지·제외 항목
    text_all = title + " " + body
    for pat in FARM_PATTERNS:
        if pat in text_all:
            fail("PROHIBITED_FARM", f"전업 농어업인 대상 공고 패턴: {pat}")
    if board == "공공일자리·교육":
        for pat in PRIVATE_FACILITY:
            if pat in text_all and ("채용" in text_all or "모집" in text_all):
                warn("PRIVATE_FACILITY", f"위탁·민간 시설 구인 의심: {pat} (직접 채용인지 확인)")
    for pat in PROMO_PATTERNS:
        if pat in title:
            warn("PROMO", f"홍보성 제외 패턴 의심: {pat}")
    if "동네 알바" in board and "여수" in city:
        fail("YEOSU_ALBA", "동네 알바 여수 완전 제외 위반")

    # 중복 판정: 제목 정확 / 공식 링크·핵심 식별자 / 제목·원제목 유사도 / 본문
    my_titles = [t for t in (title, post.get("source_title", "") or "") if t]
    my_hashes = {hashlib.sha256(norm_text(t).encode()).hexdigest()
                 for t in my_titles}
    my_token_sets = [tokens(re.sub(r"\(.*?\)", "", t)) for t in my_titles]
    body_tokens = tokens(body[:300])
    my_links = links_of(post)
    my_norm_links = {norm_url(u) for u in my_links}
    my_ids = set()
    for u in my_links:
        my_ids |= extract_ids(u)
    best = (0.0, None)
    dup_found = False
    for other in corpus:
        if other.get("id") and other.get("id") == post.get("id"):
            continue
        o_titles = [t for t in (other.get("title", "") or "",
                                other.get("source_title", "") or "") if t]
        if any(hashlib.sha256(norm_text(t).encode()).hexdigest() in my_hashes
               for t in o_titles):
            fail("DUP_EXACT", f"제목 정확 중복: {other.get('id', '?')} "
                              f"{(o_titles[0] if o_titles else '')[:40]}")
            dup_found = True
            break
        o_links = links_of(other)
        o_norm = {norm_url(u) for u in o_links}
        o_ids = set()
        for u in o_links:
            o_ids |= extract_ids(u)
        shared_ids = my_ids & o_ids
        if shared_ids:
            fail("DUP_ID", f"핵심 식별자 동일 {sorted(shared_ids)}: "
                           f"{other.get('id', '?')} "
                           f"{(o_titles[0] if o_titles else '')[:40]}")
            dup_found = True
            break
        if my_norm_links & o_norm:
            matched = next(iter(my_norm_links & o_norm))
            # 식별자 없는 목록·대표 페이지 공유(밴드 /post 등)는 경고,
            # 특정 공고를 가리키는 링크가 같으면 차단한다.
            if extract_ids(matched) or matched.count("/") >= 3:
                fail("DUP_LINK", f"공식 링크 동일: {other.get('id', '?')} "
                                 f"{(o_titles[0] if o_titles else '')[:40]}")
                dup_found = True
                break
            warn("DUP_LINK_LIST", f"목록 링크 공유: {other.get('id', '?')} "
                                  f"{(o_titles[0] if o_titles else '')[:40]}")
        for o_t in o_titles:
            o_tokens = tokens(re.sub(r"\(.*?\)", "", o_t))
            for my_tokens in my_token_sets:
                sim = jaccard(my_tokens, o_tokens)
                if sim > best[0]:
                    best = (sim, other)
    if not dup_found:
        if best[0] >= 0.7 and best[1] is not None:
            # 오래된 동일 제목은 재모집일 수 있어 경고로 낮춘다 (최근 14일 이내만 차단)
            other_date = None
            mdate = re.match(r"(20\d{2})-(\d{2})-(\d{2})", best[1].get("id", "") or "")
            if mdate:
                other_date = datetime.date(int(mdate.group(1)), int(mdate.group(2)),
                                           int(mdate.group(3)))
            recent = other_date is None or (today - other_date).days <= 14
            # 지역이 다르면 별도 글, 모음 시리즈·마감 지난 재모집은 경고로 낮춘다
            other_city = best[1].get("city", "") or ""
            if city and other_city and not (set(city.split("·")) & set(other_city.split("·"))):
                recent = False
            if "모음" in title and "모음" in (best[1].get("title") or ""):
                recent = False
            md = re.search(r"\((\d{1,2})/(\d{1,2})\s*마감\)", best[1].get("title") or "")
            if md:
                try:
                    if datetime.date(today.year, int(md.group(1)), int(md.group(2))) < today:
                        recent = False
                except ValueError:
                    pass
            msg = (f"제목 유사도 {best[0]:.2f}: {best[1].get('id', '?')} "
                   f"{(best[1].get('title') or best[1].get('source_title') or '')[:40]}")
            if recent:
                fail("DUP_TITLE", msg)
            else:
                warn("DUP_TITLE_OLD", msg + " (재모집 여부 확인)")
        elif best[0] >= 0.5 and best[1] is not None:
            o_body = tokens((best[1].get("body", "") or "")[:300])
            body_sim = jaccard(body_tokens, o_body)
            if body_sim >= 0.5:
                warn("DUP_BODY", f"제목 {best[0]:.2f}·본문 {body_sim:.2f} 유사: "
                                 f"{best[1].get('id', '?')} {(best[1].get('title') or '')[:40]}")
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description="순광 1단계 기계 린터")
    ap.add_argument("--ids", help="검사할 id (쉼표 구분, 끝자리 가능)")
    ap.add_argument("--all", action="store_true", help="전체 글 검사 (마감 검사 생략)")
    args = ap.parse_args()

    latest = json.loads((ROOT / "latest.json").read_text(encoding="utf-8"))
    posts = latest.get("posts", [])
    if args.ids:
        wanted = [s.strip() for s in args.ids.split(",") if s.strip()]
        targets = [p for p in posts
                   if any(p.get("id", "") == w or p.get("id", "").endswith("-" + w)
                          for w in wanted)]
    elif args.all:
        targets = posts
    else:
        targets = [p for p in posts if not p.get("published") and not p.get("deleted_at")]

    if not targets:
        print("검사 대상 없음")
        return 0

    # 같은 배치(회차) 내부 중복도 잡도록 검사 대상끼리도 대조군에 넣는다.
    # 자기 자신은 check_post가 id로 건너뛴다.
    corpus = load_corpus({p.get("id") for p in targets}) + list(targets)
    today = datetime.date.today()
    fail_count = warn_count = 0

    # 여수 비율 (배치 단위): 예외 게시판 제외 여수 건수
    yeosu = [p for p in targets
             if "여수" in (p.get("city") or "")
             and (p.get("board") or "").replace("💼 ", "") not in YEOSU_EXEMPT_BOARDS
             and "주간 정리" not in (p.get("title") or "") and "모음" not in (p.get("title") or "") and "마감]" not in (p.get("title") or "")]
    if len(yeosu) > 1:
        print(f"WARN [배치] YEOSU_RATIO 여수 핵심 외 {len(yeosu)}건 — 하루 0~1건 기준 확인")
        warn_count += 1

    for post in targets:
        issues = check_post(post, corpus, today, check_deadline=not args.all)
        fails = [i for i in issues if i[0] == "FAIL"]
        warns = [i for i in issues if i[0] == "WARN"]
        fail_count += len(fails)
        warn_count += len(warns)
        status = "FAIL" if fails else ("WARN" if warns else "PASS")
        print(f"{status} {post.get('id')} [{post.get('board')}] {(post.get('title') or '')[:50]}")
        for sev, rule, msg in issues:
            print(f"  {sev} {rule}: {msg}")

    print(f"결과: 대상 {len(targets)}건, FAIL {fail_count}건, WARN {warn_count}건")
    if fail_count:
        print("1단계 미통과: 보완 전 게시 금지. 통과 건만 2단계 LLM 검수로 넘길 것.")
        return 1
    print("1단계 통과: 2단계 LLM 검수(지역 적합성·문맥·어조)로 넘길 것.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
