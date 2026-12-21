#!/usr/bin/env python3
"""『차곡차곡』 블로그 원고 문체 자동 린터.

기준 문서: blog-drafts/GUIDE.md (§5 종결어미 리듬 · §6 금지 표현 · §7 모바일 호흡)

사용법:
    python3 tools/lint_blog_style.py blog-drafts/2026-12-18/
    python3 tools/lint_blog_style.py blog-drafts/2026-12-18/01-youth-culture-pass.md
    python3 tools/lint_blog_style.py blog-drafts/2026-12-18/ --strict

검사 항목:
  1. `~예요/~어요/~있어요/~없어요` 3문장 이상 연속
  2. 금지 표현 적발
     (`편이 좋아요`, `편이 안전해요`, `하는 것도 방법이에요`, `라는 이유만으로`,
      `아무 관련이 없어요`, `안내되고 있어요`, `확인되지 않았어요`,
      `계산이 또렷해져요`, `달라지더라고요`, `느껴지더라고요`,
      `오늘 내용은 ~ 바탕으로 정리했어요`, `여기가 ~ 중요한 대목`)
  3. 문단 호흡 — 일반 문단이 3문장 이상이거나 150자를 넘어 뭉친 경우

`--strict`를 붙이면 §6-4(65자 초과 문장)·§7(`첫째, 둘째` 교과서식 열거)까지 본다.
원고 파일(`NN-*.md`)은 분량도 검사한다: 공백·마크다운 기호(`# * - | >`·백틱·`[ ] ( )`)·
밑줄 태그 제외 2,000자 미만이면 위반이다(GUIDE 부록 21항, 2026-12-21 산식 명시).
표·불릿·이미지 지시·소제목은 호흡 규칙의 예외로 본다.
위반이 하나라도 있으면 종료 코드 1, 없으면 0.
"""

import argparse
import re
import sys
from pathlib import Path

SKIP_NAMES = {"REVIEW.md", "factcheck.md", "publish-log.md", "GUIDE.md"}

# 1) 해요체 단조 — 같은 어미로 끝난 문장이 3개 이상 이어지면 위반
HEYO_ENDINGS = ("예요", "이에요", "어요", "아요", "해요", "여요")
# 리듬이 바뀌는 종결(격식체·거든요·죠·청유/명령·의문·명사형)
BREAK_ENDINGS = (
    "거든요", "죠", "지요", "네요", "는데요", "습니다", "입니다", "ㅂ니다",
    "하세요", "마세요", "주세요", "보세요", "세요", "십시오", "하십시오",
    "할까요", "될까요", "인가요", "나요", "까요", "을까", "겠습니다",
)
RUN_LIMIT = 3  # 3문장 연속부터 위반

# 2) 금지 표현
BANNED = [
    (r"편이\s*좋아요", "§6-7 완곡어법 `~편이 좋아요`"),
    (r"편이\s*안전해요", "§6-7 완곡어법 `~편이 안전해요`"),
    (r"하는\s*것도\s*방법이에요", "§3 메타 제안 `~하는 것도 방법이에요`"),
    (r"라는\s*이유만으로", "§6-10 반복 구문 `~라는 이유만으로`"),
    (r"아무\s*관련이\s*없어요", "§9-2 기계적 비연관 고지"),
    (r"아무\s*관계가\s*없어요", "§9-2 기계적 비연관 고지"),
    (r"안내되고\s*있어요", "§4 피동 면책문 `~안내되고 있어요`"),
    (r"안내되고\s*있습니다", "§4 피동 면책문 `~안내되고 있습니다`"),
    (r"확인되지\s*않았어요", "§4 피동 면책문 `~확인되지 않았어요`"),
    (r"확인되지\s*않았습니다", "§4 피동 면책문 `~확인되지 않았습니다`"),
    (r"계산이\s*또렷해져요", "§6-9 어색한 AI 비유"),
    (r"달라지더라고요", "§6-8 가짜 체감 `~더라고요`"),
    (r"느껴지더라고요", "§6-8 가짜 체감 `~느껴지더라고요`"),
    (r"오늘\s*내용은.*바탕으로\s*정리했어요", "§9-6 말미 출처 자기소개 문단"),
    (r"여기가.*중요한\s*대목", "§3 메타 강조 멘트"),
]

# 3) 문단 호흡
PARA_MAX_SENTENCES = 2   # 3문장부터 경고
PARA_MAX_CHARS = 150     # 150자 초과 경고

# --strict 전용
STRICT_MAX_SENT_CHARS = 65
STRICT_ENUM = re.compile(r"(첫째|둘째|셋째|넷째)[,，]")
STRICT_META = [
    (r"살펴볼게요", "§3 메타 예고"),
    (r"살펴보겠습니다", "§3 메타 예고"),
    (r"정리해\s*봤어요", "§3 메타 예고"),
    (r"아래에서\s*정리", "§3 메타 예고"),
    (r"결론은\s*하나", "§3 메타 예고"),
    (r"먼저\s*볼\s*세\s*가지", "§3 메타 예고"),
    (r"계산이\s*또렷", "§6-9 어색한 AI 비유"),
]

HEADING = re.compile(r"^\s*\*\*.+\*\*\s*$")
TABLE_ROW = re.compile(r"^\s*\|")
# 불릿·번호 목록·이모지 항목 머리·이미지·쇼핑커넥트 지시는 호흡/어미 판정에서 제외
FIELD = re.compile(
    r"^\s*(?:[-*•▶▪·]|\d+[.)]\s|[①-⑩]|\[📷|\[쇼핑커넥트|※|출처:|📅|✅|💰|📍|👉|📌|⚠|🛒|🙋|📸|💡)"
)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
EMOJI_ONLY = re.compile(r"^[\s\W_]+$", re.U)


def classify(line: str) -> str:
    s = line.strip()
    if not s:
        return "blank"
    if HEADING.match(s):
        return "heading"
    if TABLE_ROW.match(s):
        return "table"
    if FIELD.match(s):
        return "field"
    return "prose"


def sentences(line: str) -> list:
    out = []
    for raw in SENT_SPLIT.split(line.strip()):
        s = raw.strip()
        if s:
            out.append(s)
    return out


def ending_kind(sent: str) -> str:
    """문장 종결이 해요체 단조(heyo)인지 리듬 전환(break)인지."""
    s = sent.strip().rstrip("\"'”’)]")
    if not s:
        return "other"
    if s.endswith(("?", "!")):
        return "break"
    core = s.rstrip(".")
    for e in BREAK_ENDINGS:
        if core.endswith(e):
            return "break"
    for e in HEYO_ENDINGS:
        if core.endswith(e):
            return "heyo"
    return "other"


MIN_CHARS = 2000  # 부록 21항: 공백·마크다운 기호·밑줄 태그 제외 최소 분량
MD_SYMBOLS = re.compile(r"[#*\-|>`\[\]()]")
UNDERLINE_TAG = re.compile(r"</?u>")
DRAFT_NAME = re.compile(r"^\d{2}-.*\.md$")


def char_count(text: str) -> int:
    text = UNDERLINE_TAG.sub("", text)
    text = re.sub(r"\s", "", text)
    return len(MD_SYMBOLS.sub("", text))


def check_file(path: Path, strict: bool) -> list:
    findings = []
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # 0) 분량 (원고 파일만)
    if DRAFT_NAME.match(path.name):
        n = char_count(text)
        if n < MIN_CHARS:
            findings.append({
                "kind": "분량 미달",
                "where": "전체",
                "detail": f"공백·마크다운 기호 제외 {n}자 (기준 {MIN_CHARS}자 이상)",
                "rule": "부록 21항 분량",
            })

    # 1) 3연속 해요체 종결
    run = []  # [(lineno, sentence)]

    def flush():
        if len(run) >= RUN_LIMIT:
            findings.append({
                "kind": "3연속 해요체 종결",
                "where": f"L{run[0][0]}~L{run[-1][0]}",
                "detail": "· ".join(s for _, s in run),
                "rule": "§5 종결어미 리듬",
            })

    for i, line in enumerate(lines, 1):
        kind = classify(line)
        if kind != "prose":
            flush()
            run = []
            continue
        for sent in sentences(line):
            if len(sent) < 6:
                continue
            k = ending_kind(sent)
            if k == "heyo":
                run.append((i, sent))
            else:
                flush()
                run = []
    flush()

    # 2) 금지 표현
    for i, line in enumerate(lines, 1):
        for pat, why in BANNED:
            for m in re.finditer(pat, line):
                findings.append({
                    "kind": "금지 표현",
                    "where": f"L{i}",
                    "detail": f"`{m.group(0)}` — {why}",
                    "rule": why.split()[0],
                })

    # 3) 문단 호흡
    for i, line in enumerate(lines, 1):
        if classify(line) != "prose":
            continue
        sents = sentences(line)
        if len(sents) > PARA_MAX_SENTENCES:
            findings.append({
                "kind": "문단 호흡",
                "where": f"L{i}",
                "detail": f"{len(sents)}문장이 한 줄에 뭉침 (권장 1~2문장)",
                "rule": "§7 모바일 호흡",
            })
        elif len(line.strip()) > PARA_MAX_CHARS:
            findings.append({
                "kind": "문단 호흡",
                "where": f"L{i}",
                "detail": f"{len(line.strip())}자 한 줄 (권장 150자 이하)",
                "rule": "§7 모바일 호흡",
            })

    if strict:
        for i, line in enumerate(lines, 1):
            kind = classify(line)
            if kind not in ("prose", "field"):
                continue
            if kind == "prose":
                for sent in sentences(line):
                    if len(sent) > STRICT_MAX_SENT_CHARS:
                        findings.append({
                            "kind": "strict·긴 문장",
                            "where": f"L{i}",
                            "detail": f"{len(sent)}자 — {sent[:40]}…",
                            "rule": "§6-4 65자 초과",
                        })
            if STRICT_ENUM.search(line):
                findings.append({
                    "kind": "strict·교과서식 열거",
                    "where": f"L{i}",
                    "detail": "`첫째, 둘째` 문장 열거 → `1. 2. 3.` 리스트로",
                    "rule": "§7 열거",
                })
            for pat, why in STRICT_META:
                for m in re.finditer(pat, line):
                    findings.append({
                        "kind": "strict·메타 멘트",
                        "where": f"L{i}",
                        "detail": f"`{m.group(0)}` — {why}",
                        "rule": why.split()[0],
                    })

    return findings


def main() -> int:
    ap = argparse.ArgumentParser(description="『차곡차곡』 블로그 원고 문체 린터")
    ap.add_argument("paths", nargs="+", help="원고 파일 또는 디렉터리")
    ap.add_argument("--strict", action="store_true", help="65자 초과 문장·첫째/둘째 열거까지 검사")
    args = ap.parse_args()

    targets = []
    for p in map(Path, args.paths):
        if p.is_dir():
            targets.extend(sorted(x for x in p.glob("*.md") if x.name not in SKIP_NAMES))
        elif p.is_file():
            targets.append(p)
        else:
            print(f"경로를 찾지 못했습니다: {p}", file=sys.stderr)

    if not targets:
        print("검사할 원고가 없습니다.", file=sys.stderr)
        return 2

    total = 0
    mode = "strict" if args.strict else "기본"
    print(f"「차곡차곡」 문체 린터 ({mode}) — 기준: blog-drafts/GUIDE.md §5·§6·§7\n")

    for path in targets:
        findings = check_file(path, args.strict)
        total += len(findings)
        if not findings:
            print(f"✓ {path} — 위반 0건")
            continue
        print(f"✗ {path} — 위반 {len(findings)}건")
        for f in findings:
            print(f"    [{f['kind']}] {f['where']}  ({f['rule']})")
            print(f"      → {f['detail']}")
        print()

    if total == 0:
        print(f"총 0건 — 통과 (대상 {len(targets)}편)")
        return 0
    print(f"총 {total}건 — 수정 필요 (대상 {len(targets)}편)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
