PASS

### special-am/special-housing-subscription-deduction.md
- 검수 일시: 2026-12-28 08:5x KST · 검수자: Gemini API (`gemini-flash-latest`) · 판정: **PASS** (재검수)
- 직전 REVISE 지적 반영: 부록 26항 수식어 `그대로` → `바로` 수정. 밑줄 지적은 부록 10항대로 마감일 핵심 명사구 2곳에만 적용한 소명 확인 완료.
- 린터: `python3 tools/lint_blog_style.py --strict blog-drafts/2026-12-28/special-am/` 0건. 분량 2,012자(공백·마크다운 기호·밑줄 태그 제외).

### special-am/special-housing-subscription-deduction.md (`4c0ee5c`)
- 검수 일시: 2026-12-28 09:25 KST · 검수자: Gemini API (`gemini-3.5-flash`) · 판정: **REVISE**
- 핵심 지적:
  1. **§6-2 동일 명사 중복**: 「12월 31일 전에 볼 순서예요」 섹션 2번째 문단에서 '기준' 명사가 연속으로 중복 표현됨 (`기준을 넘는 경우가 있거든요. 기준을 넘으면...`).
  2. **부록 15항 AI식 비유·조언 금지**: 「12월 31일 전에 볼 순서예요」 마지막 문단 끝 문장에 '달력에 따로 적어 두면...' 조언 구문 사용 (`두 날짜를 달력에 따로 적어 두면 헷갈리지 않죠.`).

### special-am/publish-log.md (`0e7f5f0`)
- 검수 일시: 2026-12-28 11:25 KST · 검수자: Gemini API (`gemini-3.5-flash`) · 판정: **REVISE**
- 핵심 지적:
  1. 부록 21항 · §10-1 (분량 미달): 실측 분량이 공백·마크다운 제외 271자로 최소 기준(2,000자)에 미달함 (즉시 REVISE 사유).
  2. §2-1 · §9-6 · §9-7 · 부록 25항 (필수 요소 누락): 블로그 본문 원고가 아닌 발행 기록 메타데이터만 입력되어 핵심 3줄 박스(§2-1), 계산 사례(부록 25항), 한 줄 판단(§9-7), 말미 고지(§9-6) 등 필수 구조가 누락됨.
