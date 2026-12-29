#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
daangn_mac_poster.py v2 — 맥북 일반 크롬 OS 네이티브 입력 게시
확장 프로그램 / CDP / Playwright 사용 금지.
open + pbcopy + PyAutoGUI 마우스/키보드/스크롤만 사용.

v2 추가:
  - 글쓰기 전 자동 스크롤 (홈에서 아래로 훑고 글쓰기 버튼 위치로 복귀)
  - 게시판 드롭다운 클릭 → 게시판 항목 클릭 (게시판별 좌표 calibrate)
  - 사진 첨부: 파일 선택 창에서 Cmd+Shift+G 로 경로 입력
  - sungwang-sync/posts/<오늘>.json 에서 오늘 미발행 초안 자동 읽기
    (published 없음 + skipped 아님 + scheduled_time 오늘, 시각순)
  - 중복 방지: ~/.daangn_mac_posted.json 에 제출한 draft id 기록, 재제출 금지
  - 잠금: ~/.daangn_mac_poster.lock (동시 실행 방지, 30분 지나면 무시)
  - launchd용: --auto --yes --jitter 600 (무작위 지연 후 due 초안 게시)

사용법:
  pip3 install pyautogui            # pyperclip 선택, 없으면 pbcopy
  python3 tools/daangn_mac_poster.py check
  python3 tools/daangn_mac_poster.py calibrate   # 좌표 저장 (스크롤된 상태 기준)
  python3 tools/daangn_mac_poster.py list        # 오늘 미발행 초안만 출력 (게시 안 함)
  python3 tools/daangn_mac_poster.py post --auto --dry-run
  python3 tools/daangn_mac_poster.py post --auto            # due 된 것 1건
  python3 tools/daangn_mac_poster.py post --auto --all-due  # due 전부 (건당 간격 유지)
  python3 tools/daangn_mac_poster.py post --id 2026-12-27-676
  python3 tools/daangn_mac_poster.py post --test            # 내장 테스트 글 1건

손쉬운 사용 허용 (필수):
  시스템 설정 → 개인정보 보호 및 보안 → 손쉬운 사용
  → 터미널(Terminal/iTerm)과 Python 켜기. 목록에 없으면 + 로 추가.
  허용 후 터미널 완전 종료 후 재실행.

주의:
  - 실행 중 마우스/키보드 건드리지 말 것 (중단: 마우스를 화면 좌상단 모서리로)
  - 차단 문구가 뜨면 재시도 금지. 스크립트는 글 1건당 등록 1회만 제출하고,
    제출한 id는 기록해 다시 올리지 않는다.
  - 크롬 창 크기/위치/스크롤 기준을 바꾸면 calibrate 다시 할 것.
  - 저장소 위치: 기본은 이 스크립트 기준 ../ (sungwang-sync 루트).
    다르면 --repo ~/sungwang-sync 또는 환경변수 SUNGWANG_REPO.
"""
import argparse, json, os, random, subprocess, sys, time
from collections import deque
from datetime import datetime
from pathlib import Path

CAFE_URL = "https://cafe.daangn.com/sungwang-sosigt"
COORDS_PATH = Path.home() / ".daangn_mac_coords.json"
POSTED_PATH = Path.home() / ".daangn_mac_posted.json"
LOCK_PATH = Path.home() / ".daangn_mac_poster.lock"
FAIL_PATH = Path.home() / ".daangn_mac_fails.json"
LOG_PATH = Path.home() / ".daangn_mac_poster.log"

# 게시판 이름 → 좌표 키. posts JSON의 board 값과 맞춘다.
BOARDS = {
    "동네 뉴스·수다방": "board_news",
    "공공일자리·교육": "board_jobs",
    "대기업·공기업": "board_corp",
    "지원금·복지": "board_support",
    "동네 알바·단기": "board_alba",
    "마트·할인·생활혜택": "board_mart",
    "동네 축제·행사·체험": "board_festival",
}
# Lv.2 등급 안내 배너가 안 뜨는 일반 게시판 (필독공지·가입인사 포함, 나머지 게시판은 배너 높이만큼 +lv2_offset_y)
NON_LV2_BOARDS = {"board_news", "board_alba"}
BOARD_ALIASES = {
    "동네 축제·영화·신규오픈": "board_festival",
    "동네 수다방": "board_news",
    "💼 공공일자리·교육": "board_jobs",
    "🏭 대기업·공기업": "board_corp",
    "💰 지원금·복지": "board_support",
    "🧑‍💼 동네 알바·단기": "board_alba",
    "🛒 마트·할인·생활혜택": "board_mart",
    "🎉 동네 축제·행사·체험": "board_festival",
    "📰 동네 뉴스·수다방": "board_news",
}

POINTS = [
    ("write_btn", "① 글쓰기 버튼 (카페 홈, 자동 스크롤 후 복귀한 상태)"),
    ("board_dropdown", "② 게시판 드롭다운 (글쓰기 화면, 닫힌 상태의 선택 칸)"),
] + [(key, f"게시판 항목 '{name}' (드롭다운 연 상태)") for name, key in BOARDS.items()] + [
    ("title_input", "③ 제목 칸"),
    ("body_input", "④ 본문 칸"),
    ("photo_btn", "⑤ 사진 첨부 버튼 (본문 칸에서, 선택 s=건너뛰기)"),
    ("submit_btn", "⑥ 등록 버튼 (본문 입력 후 스크롤 내린 상태)"),
]

TEST_TITLE = "[12/27 동네 뉴스] 폭설 여객선 28척 통제·광주~순천 52분 외 3건"
TEST_BODY = """[순천]

- 경전선 광주송정~순천 전철화 사업에 국비 999억 원이 확보돼 내년 일부 구간에서 공사가 시작될 예정입니다. 2030년 개통을 목표로 하고, 끝나면 광주역에서 순천역까지 열차 시간이 2시간 32분에서 52분으로 줄어요.
출처: 연합뉴스 (2026-12-27)"""


def log(msg):
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    try:
        if LOG_PATH.exists() and LOG_PATH.stat().st_size > 1_000_000:
            lines = LOG_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()[-500:]
            LOG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def run_t(cmd, timeout=15, **kw):
    try:
        return subprocess.run(cmd, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        log(f"명령 시간 초과, 중단: {cmd[0]}")
        raise SystemExit(1)


def is_screen_locked():
    """launchd 무인 실행 시 잠금 화면 헛클릭 방지 (Quartz 없으면 False로 통과)."""
    try:
        r = subprocess.run(
            ["python3", "-c",
             "import Quartz; d=Quartz.CGSessionCopyCurrentDictionary(); "
             "print(1 if d and d.get('CGSSessionScreenIsLocked') else 0)"],
            capture_output=True, text=True, timeout=3,
        )
        return r.stdout.strip() == "1"
    except Exception:
        return False


def pause(lo=1.5, hi=2.5):
    time.sleep(random.uniform(lo, hi))


def get_pyautogui():
    try:
        import pyautogui
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.3
        return pyautogui
    except ImportError:
        log("pyautogui 없음 → pip3 install pyautogui")
        sys.exit(1)


def clipboard_copy(text):
    try:
        import pyperclip
        pyperclip.copy(text)
    except ImportError:
        subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)


def repo_root(arg=None):
    if arg:
        return Path(arg).expanduser()
    if os.environ.get("SUNGWANG_REPO"):
        return Path(os.environ["SUNGWANG_REPO"]).expanduser()
    return Path(__file__).resolve().parent.parent


# ---------- 초안 읽기 ----------
def load_today_drafts(repo, date=None):
    """posts/<date>.json (없으면 latest.json)에서 그날 미발행 초안만."""
    date = date or datetime.now().strftime("%Y-%m-%d")
    path = repo / "posts" / f"{date}.json"
    if not path.exists():
        path = repo / "latest.json"
    if not path.exists():
        log(f"초안 파일 없음: {repo}/posts/{date}.json, latest.json")
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    posts = data.get("posts", []) if isinstance(data, dict) else data
    drafts = []
    for p in posts:
        if p.get("published") or p.get("skipped") or p.get("status") == "skipped":
            continue
        sched = str(p.get("scheduled_time") or "")
        if not sched.startswith(date):
            continue
        if not p.get("title") or not p.get("body"):
            continue
        drafts.append(p)
    drafts.sort(key=lambda p: str(p.get("scheduled_time")))
    return drafts


def posted_ids(repo=None):
    ids = set()
    if POSTED_PATH.exists():
        ids |= set(json.loads(POSTED_PATH.read_text(encoding="utf-8")))
    if repo:
        hp = repo / "posted_history.json"
        if hp.exists():
            data = json.loads(hp.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                ids |= set(data.get("posted_ids", []))
    return ids


def mark_posted(draft_id):
    ids = posted_ids()
    ids.add(draft_id)
    tmp = POSTED_PATH.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(sorted(ids), ensure_ascii=False, indent=2))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, POSTED_PATH)


def close_find_bar():
    """Safari 찾기 바 30px 밀림 원천 차단: 물리 Esc(key code 53) 2회."""
    for _ in range(2):
        run_t(["osascript", "-e", 'tell application "System Events" to key code 53'],
              capture_output=True, text=True, timeout=5)
        time.sleep(0.15)


def fail_counts():
    try:
        return json.loads(FAIL_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def record_fail(draft_id):
    d = fail_counts(); d[draft_id] = d.get(draft_id, 0) + 1
    FAIL_PATH.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d[draft_id]


def due_drafts(repo, all_due=False):
    now = datetime.now().astimezone()
    done = posted_ids(repo)
    fails = fail_counts()
    out = []
    for p in load_today_drafts(repo):
        if p.get("id") in done or fails.get(p.get("id"), 0) >= 3:
            continue
        rs = p.get("review_status")
        if rs is not None and rs != "ready":
            continue
        try:
            sched = datetime.fromisoformat(str(p["scheduled_time"]))
        except ValueError:
            continue
        if sched <= now:
            out.append(p)
    return out if all_due else out[:1]


# ---------- 화면 동작 ----------
def focus_safari():
    """오른쪽 Chrome(뚱이)이 중간에 덮어도 클릭 직전에 Safari를 맨 앞으로 복귀."""
    run_t(["osascript", "-e", 'tell application "Safari" to activate'],
          capture_output=True, text=True, timeout=5)


def click(pg, coords, key, required=True, dy=0):
    if key not in coords:
        if required:
            log(f"좌표 없음: {key} → calibrate 다시 실행")
            sys.exit(1)
        return False
    focus_safari()
    x, y = coords[key]
    y = int(y) + int(dy)
    pg.moveTo(x, y, duration=random.uniform(0.4, 0.8))
    pause(0.3, 0.6)
    pg.mouseDown(x, y)
    time.sleep(0.18)
    pg.mouseUp(x, y)
    pause()
    return True


def paste(pg, text):
    clipboard_copy(text)
    pause(0.4, 0.7)
    # 한글 IME에서도 100% 안정적으로 Cmd+V 실행 (물리 key code 9)
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 9 using command down'])
    pause()


def auto_scroll(pg):
    """홈에서 아래로 훑어보고 맨 위로 복귀. 글쓰기 버튼 좌표는 복귀 상태 기준."""
    w, h = pg.size()
    pg.moveTo(w // 2, h // 2, duration=random.uniform(0.4, 0.7))
    pause(0.5, 1.0)
    for _ in range(random.randint(3, 5)):
        pg.scroll(-random.randint(400, 700))
        pause(0.8, 1.4)
    pg.hotkey("command", "Up")  # 맨 위로
    pause(1.0, 1.6)
    pg.scroll(10000)
    pause(1.0, 1.6)


def attach_photo(pg, coords, photo, dy=0):
    photo = Path(photo).expanduser()
    if not photo.exists():
        log(f"사진 파일 없음, 첨부 건너뜀: {photo}")
        return
    pause(0.6, 0.9)
    if "photo_btn" not in coords:
        log("photo_btn 좌표 없음, 첨부 건너뜀")
        return
    px, py = coords["photo_btn"]
    py = int(py) + int(dy)
    focus_safari()
    pg.moveTo(px, py, duration=random.uniform(0.4, 0.7))
    pause(0.3, 0.5)
    pg.mouseDown(x=px, y=py, button="left")
    time.sleep(0.18)
    pg.mouseUp(x=px, y=py, button="left")
    log(f"photo_btn 실제 클릭(180ms 누름, dy={dy}): ({px}, {py})")
    pause(2.0, 2.8)  # Safari 파일 열기 시트 완전 오픈 대기
    # 한글 IME 100% 무시: Cmd+Shift+G (key code 5), Cmd+V (key code 9), Return (key code 36)
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 5 using {command down, shift down}'])
    pause(0.9, 1.3)
    clipboard_copy(str(photo))
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 9 using command down'])
    pause(0.6, 0.9)
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 36'])  # 경로 확정
    pause(1.0, 1.5)
    subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 36'])  # 파일 선택 확정
    pause(3.0, 4.0)  # 사진 업로드 완료 대기


def clean_body(body):
    """내부용 줄 제거: 카드 후보, 전단 없음 안내. 가입인사 필수 줄은 남긴다."""
    lines = [ln for ln in body.splitlines()
             if not ln.strip().startswith("카드 후보")
             and "전단 없음" not in ln]
    text = "\n".join(lines).strip()
    return "\n".join("\u200b" if not ln.strip() else ln for ln in text.splitlines())


def get_safari_daangn_url():
    script = '''tell application "Safari"
  repeat with w in windows
    repeat with t in tabs of w
      if (URL of t) contains "daangn" then
        return URL of t
      end if
    end repeat
  end repeat
  return ""
end tell'''
    r = run_t(["osascript", "-e", script], capture_output=True, text=True)
    return r.stdout.strip()


def _find_yellow_boxes(pg, win_bounds=(0, 31, 738, 811), top_exclude_pt=130):
    """Safari 왼쪽 창에서 현재 매치 단어의 노란 하이라이트 박스 목록(논리 좌표)을 반환."""
    left, top, right, bottom = win_bounds
    sw, sh = pg.size()
    shot = pg.screenshot().convert("RGB")
    iw, ih = shot.size
    sx, sy = iw / sw, ih / sh
    px = shot.load()

    x0 = max(0, int((left + 8) * sx))
    x1 = min(iw, int((right - 8) * sx))
    y0 = max(0, int(top_exclude_pt * sy))
    y1 = min(ih, int((bottom - 6) * sy))

    step = 2
    grid_w = (x1 - x0 + step - 1) // step
    grid_h = (y1 - y0 + step - 1) // step
    yellow = bytearray(grid_w * grid_h)

    for gy in range(grid_h):
        py = y0 + gy * step
        row_off = gy * grid_w
        for gx in range(grid_w):
            r, g, b = px[x0 + gx * step, py]
            if r >= 225 and g >= 200 and b <= 135 and (r - b) >= 105 and (g - b) >= 85:
                yellow[row_off + gx] = 1

    visited = bytearray(grid_w * grid_h)
    boxes = []
    for idx in range(grid_w * grid_h):
        if not yellow[idx] or visited[idx]:
            continue
        q = deque([idx])
        visited[idx] = 1
        min_x = max_x = idx % grid_w
        min_y = max_y = idx // grid_w
        count = 0
        while q:
            cur = q.popleft()
            cx, cy = cur % grid_w, cur // grid_w
            count += 1
            if cx < min_x:
                min_x = cx
            if cx > max_x:
                max_x = cx
            if cy < min_y:
                min_y = cy
            if cy > max_y:
                max_y = cy
            for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                if 0 <= nx < grid_w and 0 <= ny < grid_h:
                    nidx = ny * grid_w + nx
                    if yellow[nidx] and not visited[nidx]:
                        visited[nidx] = 1
                        q.append(nidx)

        bx0 = (x0 + min_x * step) / sx
        bx1 = (x0 + max_x * step) / sx
        by0 = (y0 + min_y * step) / sy
        by1 = (y0 + max_y * step) / sy
        bw, bh = bx1 - bx0, by1 - by0
        if count >= 12 and 24 <= bw <= 150 and 12 <= bh <= 55:
            boxes.append({
                "x": int((bx0 + bx1) / 2),
                "y": int((by0 + by1) / 2),
                "w": round(bw, 1),
                "h": round(bh, 1),
                "area": count,
            })
    return boxes


def click_submit_by_find_highlight(pg, keyword="글쓰기", win_bounds=(0, 31, 738, 811),
                                   max_jumps=25, fail_shot="/tmp/daangn_submit_fail.png"):
    """Safari 메뉴 '편집→찾기→찾기…'로 Find 바를 열고 노란 하이라이트(#FFE600~#FFFF55) 중심을
    Escape를 누르지 않은 상태(뷰포트 32pt 밀림 방지)에서 그대로 180ms 클릭한다."""
    subprocess.run(["pbcopy"], input=keyword.encode("utf-8"), check=True)
    time.sleep(0.2)
    r = subprocess.run(["osascript", "-e", '''tell application "Safari" to activate
delay 0.2
tell application "System Events"
  tell process "Safari"
    try
      click menu item "찾기…" of menu 1 of menu item "찾기" of menu "편집" of menu bar 1
    on error
      key code 3 using command down
    end try
  end tell
end tell'''], capture_output=True, text=True)
    if r.returncode != 0:
        log(f"Find 메뉴 열기 경고: {r.stderr.strip()}")
    time.sleep(0.45)
    subprocess.run(["osascript", "-e", '''tell application "System Events"
  tell process "Safari"
    try
      click menu item "붙여넣기" of menu "편집" of menu bar 1
    on error
      key code 9 using command down
    end try
  end tell
end tell'''])
    time.sleep(0.45)

    def current_match():
        boxes = _find_yellow_boxes(pg, win_bounds=win_bounds)
        if not boxes:
            return None, None
        best = max(boxes, key=lambda b: b["y"])
        sig = (best["x"] // 15, best["y"] // 15)
        return sig, best

    candidates = []
    seen_coords = set()
    cur_sig = None

    sig0, best0 = current_match()
    if best0:
        seen_coords.add(sig0)
        candidates.append((sig0, best0))
        cur_sig = sig0
        log(f"Find 초기 매치: ({best0['x']}, {best0['y']}) w={best0['w']} h={best0['h']}")

    for step_idx in range(max_jumps):
        pg.press("enter")
        time.sleep(0.45)
        sig, best = current_match()
        if not best:
            log(f"Find 매치 #{step_idx + 1}: 노란 하이라이트 미검출")
            continue
        log(f"Find 매치 #{step_idx + 1}: ({best['x']}, {best['y']}) w={best['w']} h={best['h']}")
        cur_sig = sig
        if sig in seen_coords:
            break
        seen_coords.add(sig)
        candidates.append((sig, best))

    if not candidates:
        try:
            pg.screenshot().save(fail_shot)
            log(f"노란 하이라이트 탐색 실패 → 스크린샷 저장: {fail_shot}")
        except Exception as e:
            log(f"실패 스크린샷 저장 오류: {e}")
        return False

    target_sig, target = max(candidates, key=lambda item: item[1]["y"])
    if cur_sig != target_sig:
        found = False
        for _ in range(max_jumps + 1):
            subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 5 using {command down, shift down}'])
            time.sleep(0.4)
            sig, best = current_match()
            if best:
                cur_sig = sig
                if sig == target_sig:
                    target = best
                    found = True
                    break
        if not found:
            log(f"target 매치 복귀 실패 (target_sig={target_sig}, cur_sig={cur_sig})")
            pg.screenshot().save(fail_shot)
            return False

    # Escape를 누르면 찾기 바가 닫히며 페이지가 위로 ~32pt 밀리므로 누르지 않고 바로 클릭
    tx, ty = target["x"], target["y"]
    log(f"등록 버튼('글쓰기') 노란 하이라이트 클릭: ({tx}, {ty})")
    pg.moveTo(tx, ty, duration=random.uniform(0.3, 0.55))
    time.sleep(0.25)
    pg.mouseDown(x=tx, y=ty, button="left")
    time.sleep(0.18)
    pg.mouseUp(x=tx, y=ty, button="left")
    time.sleep(2.0)
    return True


def find_submit_bar(pg, x_max_ratio=0.55):
    """당근 글쓰기 화면 하단의 회색 전체폭 '글쓰기' 버튼(#F3F4F5)을 픽셀로 자동 탐색.
    순백색(#FFFFFF) 배경은 제외(<=249)하고 버튼 높이(40~160px, Retina)만 선택한다."""
    shot = None
    bar_rows = []
    try:
        sw, sh = pg.size()
        shot = pg.screenshot().convert("RGB")
        iw, ih = shot.size
        sx, sy = iw / sw, ih / sh
        px = shot.load()
        x_end = int(iw * x_max_ratio)
        # 연속된 회색 가로줄(버튼) 높이 구간 탐색 (#FFFFFF 배제를 위해 상한 249, 하단 절반만 스캔)
        for y in range(int(ih * 0.45), int(ih * 0.98), 2):
            hits = 0
            xs = []
            for x in range(int(iw * 0.02), x_end, 4):
                r, g, b = px[x, y]
                if (235 <= r <= 249 and 235 <= g <= 249 and 235 <= b <= 249
                        and abs(r - g) <= 6 and abs(g - b) <= 6):
                    hits += 1
                    xs.append(x)
            if hits >= int((x_end * 0.35) / 4):
                bar_rows.append((y, min(xs), max(xs)))
        if not bar_rows:
            shot.save("/tmp/daangn_submit_fail.png")
            log("submit 바 탐색 실패: bar_rows=0 → /tmp/daangn_submit_fail.png 저장")
            return None
        # 연속 세로 블록 중 배경/푸터 거대 덩어리를 제외하고
        # 실제 버튼 높이(Retina 기준 40~160px) 블록만 골라 가장 아래 버튼 선택
        blocks = []
        cur = [bar_rows[0]]
        for item in bar_rows[1:]:
            if item[0] - cur[-1][0] <= 4:
                cur.append(item)
            else:
                blocks.append(cur)
                cur = [item]
        blocks.append(cur)
        btn_blocks = [b for b in blocks if 40 <= (b[-1][0] - b[0][0]) <= 160]
        if btn_blocks:
            best = btn_blocks[-1]
        else:
            small = [b for b in blocks if (b[-1][0] - b[0][0]) < 200]
            if not small:
                shot.save("/tmp/daangn_submit_fail.png")
                log(f"submit 바 탐색 실패: rows={len(bar_rows)} y={bar_rows[0][0]}..{bar_rows[-1][0]} 블록={len(blocks)} → /tmp/daangn_submit_fail.png 저장")
                return None
            best = small[-1]
        mid_y = (best[0][0] + best[-1][0]) / 2
        mid_x = (best[len(best) // 2][1] + best[len(best) // 2][2]) / 2
        return (int(mid_x / sx), int(mid_y / sy))
    except Exception as e:
        if shot is not None:
            try:
                shot.save("/tmp/daangn_submit_fail.png")
            except Exception:
                pass
        log(f"submit 바 자동 탐색 실패: {e} → /tmp/daangn_submit_fail.png 저장")
        return None


def snap_daangn_window_left():
    """Safari 전용 — Meta Muse 디버깅 바 0%, Chrome(똘이·뚱이) 완전 격리.
    당근 탭을 카페 홈으로 이동하고 창을 항상 {0, 31, 738, 811}로 절대 고정."""
    script = '''tell application "Safari"
  activate
  if (count of windows) is 0 then
    make new document with properties {URL:"https://cafe.daangn.com/sungwang-sosigt"}
  end if
  repeat with w in windows
    repeat with t in tabs of w
      if (URL of t) contains "daangn" then
        set current tab of w to t
        set URL of t to "https://cafe.daangn.com/sungwang-sosigt"
        set bounds of w to {0, 31, 738, 811}
        set index of w to 1
        return "OK"
      end if
    end repeat
  end repeat
  set w to front window
  set URL of current tab of w to "https://cafe.daangn.com/sungwang-sosigt"
  set bounds of w to {0, 31, 738, 811}
  return "OK_NEW"
end tell'''
    r = run_t(["osascript", "-e", script], capture_output=True, text=True)
    log(f"Safari 당근 창 왼쪽 정렬: {r.stdout.strip() or r.stderr.strip()}")


def post_one(pg, coords, title, body, board=None, photo=None, draft_id=None):
    # 알 수 없는 게시판은 잘못된 곳에 올리지 않도록 즉시 중단
    board_key = BOARDS.get(board or "") or BOARD_ALIASES.get(board or "")
    if not board_key:
        log(f"알 수 없는 게시판 '{board}' — 게시 중단")
        return False
    # Safari 전용: Chrome(똘이·뚱이·Meta Muse 바) 완전 분리 + 카페 홈 자동 이동 + 절대 좌표 정렬
    run_t(["open", "-a", "Safari"])
    pause(0.8, 1.2)
    snap_daangn_window_left()
    pause(2.0, 2.8)  # 카페 홈 로딩 대기
    # 이전 실행에서 Safari 찾기 바가 남아 있으면 화면이 ~30px 밀리므로 시작 시 Esc 2회 닫기
    close_find_bar()
    pause(0.2, 0.3)
    try:
        return _post_one_inner(pg, coords, title, body, board_key, photo, draft_id)
    finally:
        # 성공·실패·예외 무관하게 항상 찾기 바 정리
        close_find_bar()


def _post_one_inner(pg, coords, title, body, board_key, photo=None, draft_id=None):
    cur_url = get_safari_daangn_url()
    if "cafe.daangn.com/sungwang-sosigt" not in cur_url:
        log(f"카페 URL 아님(로그인 풀림/잠금 의심): '{cur_url}' — 게시 중단")
        return False
    # 글쓰기 버튼 클릭부터 시작
    click(pg, coords, "write_btn")
    pause(1.0, 1.6)
    # 게시판: 드롭다운 열고 항목 클릭
    if "board_dropdown" in coords:
        click(pg, coords, "board_dropdown")
        pause(0.8, 1.2)
    click(pg, coords, board_key)
    pause(0.8, 1.2)
    pg.scroll(2000)  # 게시판 선택 중 밀림 방지
    pause(0.2, 0.3)
    # Lv.2 제한 게시판은 상단 '[Lv.2] 성실 멤버' 배너 높이(+lv2_offset_y) 자동 보정
    dy = 0 if board_key in NON_LV2_BOARDS else int(coords.get("lv2_offset_y", 0))
    if dy:
        log(f"Lv.2 게시판 배너 보정 적용: dy=+{dy}px ({board_key})")
    # 1) 파일 열기 창이 Safari 창을 오른쪽으로 밀기 전에 제목·본문부터 완벽하게 입력!
    #    (lv2_offset_y 보정 덕분에 Lv.2 게시판 배너가 있어도 1px 오차 없음)
    click(pg, coords, "title_input", dy=dy)
    pause(0.3, 0.5)
    paste(pg, title)
    click(pg, coords, "body_input", dy=dy)
    pause(0.2, 0.3)
    paste(pg, clean_body(body))
    # 2) 커서를 본문 맨 위(Cmd+Up)로 올려 빈 줄 하나 만든 뒤, 맨 위에 썸네일 첨부
    if photo:
        pause(0.4, 0.6)
        subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 126 using command down'])
        pause(0.3, 0.4)
        subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 36'])
        pause(0.2, 0.3)
        subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 126'])
        pause(0.3, 0.5)
        pg.scroll(2000)
        pause(0.4, 0.6)
        attach_photo(pg, coords, photo, dy=dy)
        pause(1.5, 2.0)
    # 회색 버튼 대신 Cmd+F '글쓰기'의 Safari 노란 하이라이트(#FFE600~#FFFF55) 정중앙을 180ms 클릭
    pause(0.8, 1.2)
    before_url = get_safari_daangn_url()
    log("등록('글쓰기') 버튼 클릭 — Cmd+F 노란 하이라이트 방식 (딱 1회 제출)")
    clicked = click_submit_by_find_highlight(pg, keyword="글쓰기")
    if not clicked:
        log("노란 하이라이트 실패 → 게시 중단 (엉뚱한 버튼 클릭 방지)")
        return False
    # 네트워크 지연 대비 1초 간격 최대 12초 폴링 (/posts/ 글 URL만 성공 인정)
    if draft_id and draft_id != "test":
        mark_posted(draft_id)
        log(f"중복 방지 선기록 완료: {draft_id}")
    after_url = before_url
    ok = False
    for _ in range(12):
        time.sleep(1.0)
        after_url = get_safari_daangn_url()
        if (after_url and after_url != before_url
                and "/posts/" in after_url and "/posts/new" not in after_url):
            ok = True
            break
    log(f"URL 확인: {before_url} → {after_url} (성공={ok})")
    # 게시 후 크롬 창을 맨 위로 (사용자 작업 화면 복원)
    try:
        subprocess.run(
            ["osascript", "-e", 'tell application "Google Chrome" to activate'],
            timeout=10, capture_output=True)
    except Exception:
        pass
    return ok


# ---------- 명령 ----------
def check(repo):
    print(f"python: {sys.executable}")
    try:
        import pyautogui
        print("pyautogui: OK", pyautogui.size())
    except Exception as e:
        print("pyautogui: 없음/오류", e, "→ pip3 install pyautogui")
    try:
        import pyperclip
        print("pyperclip: OK")
    except ImportError:
        print("pyperclip: 없음 (pbcopy 사용, 문제 없음)")
    print(f"저장소: {repo}")
    print(f"좌표 파일: {COORDS_PATH} ({'있음' if COORDS_PATH.exists() else '없음 — calibrate 먼저'})")
    print(f"오늘 미발행 초안: {len(load_today_drafts(repo))}건")
    print("\n손쉬운 사용: 시스템 설정 → 개인정보 보호 및 보안 → 손쉬운 사용")
    print("→ 터미널과 Python 켜기. 허용 후 터미널 완전 종료 후 재실행.")


def calibrate():
    pg = get_pyautogui()
    subprocess.run(["open", "-a", "Safari"])
    print("Safari를 활성화했습니다. {0, 31, 738, 811} 전체 너비 그대로 유지하세요.")
    print("각 항목에 마우스 올려두고 터미널로 돌아와 Enter (s=건너뛰기, 기존 값 유지)")
    coords = {}
    if COORDS_PATH.exists():
        coords = json.loads(COORDS_PATH.read_text(encoding="utf-8"))
    for key, label in POINTS:
        ans = input(f"\n{label} 에 마우스 올려두고 Enter: ").strip().lower()
        if ans == "s":
            print("  건너뜀 (기존 값 유지)")
            continue
        x, y = pg.position()
        coords[key] = [int(x), int(y)]
        print(f"  저장: {key} = ({x}, {y})")
    COORDS_PATH.write_text(json.dumps(coords, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    print(f"\n좌표 저장 완료: {COORDS_PATH}")


def list_drafts(repo):
    drafts = load_today_drafts(repo)
    done = posted_ids()
    if not drafts:
        print("오늘 미발행 초안 없음")
        return
    for p in drafts:
        mark = " (이미 제출 기록 있음)" if p.get("id") in done else ""
        print(f"{p.get('scheduled_time')} [{p.get('board')}] {p.get('title')}{mark}")


def acquire_lock():
    try:
        fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if time.time() - LOCK_PATH.stat().st_mtime < 1800:
            log("다른 실행이 진행 중이라 종료 (잠금 파일 30분 이내)")
            sys.exit(0)
        LOCK_PATH.unlink(missing_ok=True)
        return acquire_lock()
    os.write(fd, str(os.getpid()).encode("utf-8"))
    os.close(fd)


def release_lock():
    try:
        if LOCK_PATH.read_text(encoding="utf-8").strip() == str(os.getpid()):
            LOCK_PATH.unlink(missing_ok=True)
    except OSError:
        pass


def post(args):
    now = datetime.now()
    if args.auto and not (8 <= now.hour < 20):
        return
    repo = repo_root(args.repo)
    if args.auto and not args.dry_run:
        r = run_t(["git", "-C", str(repo), "pull", "--ff-only"],
                  capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            log(f"git pull 실패, 게시 중단: {r.stderr.strip()}")
            return
    if args.test:
        jobs = [{"id": "test", "title": TEST_TITLE, "body": TEST_BODY,
                 "board": "동네 뉴스·수다방"}]
    elif args.id:
        if args.id in posted_ids(repo):
            log(f"이미 제출 기록 있음(posted_ids): {args.id}")
            return
        jobs = [p for p in load_today_drafts(repo) if p.get("id") == args.id]
        if not jobs:
            log(f"초안 없음 또는 이미 발행됨: {args.id}")
            return
    else:
        jobs = due_drafts(repo, all_due=args.all_due)
    if not jobs:
        log("게시할 due 초안 없음")
        return
    for p in jobs:
        log(f"대상: {p.get('scheduled_time')} [{p.get('board')}] {p.get('title')}")
    if args.dry_run:
        log("dry-run이라 게시하지 않음")
        return
    if not COORDS_PATH.exists():
        log("좌표 파일 없음 → 먼저 calibrate")
        sys.exit(1)
    coords = json.loads(COORDS_PATH.read_text(encoding="utf-8"))
    acquire_lock()
    try:
        if is_screen_locked():
            log("화면이 잠겨 있어 게시를 건너뜁니다.")
            return
        if args.jitter:
            wait = random.randint(0, args.jitter)
            log(f"무작위 지연 {wait}초")
            time.sleep(wait)
        if not args.yes:
            print("5초 뒤 시작합니다. 마우스/키보드 건드리지 마세요. (중단: 좌상단 모서리)")
            time.sleep(5)
        pg = get_pyautogui()
        for i, p in enumerate(jobs):
            if i:
                pause(20, 40)  # 같은 구간 간격
            photo = args.photo
            if not photo and p.get("images"):
                cand = repo / p["images"][0]
                if not cand.exists():
                    log(f"썸네일 파일 없음 — 게시 중단: {cand}")
                    continue
                photo = str(cand)
            ok = False
            for attempt in range(3):
                try:
                    ok = post_one(pg, coords, p["title"], p["body"],
                                  board=p.get("board"), photo=photo, draft_id=p.get("id"))
                except SystemExit:
                    ok = False
                if ok:
                    break
                log(f"게시 실패 — 재시도 {attempt + 1}/3: {p.get('id')}")
                pause(5, 10)
            if not ok:
                n = record_fail(p.get("id"))
                log(f"게시 실패 {n}회 — 다음 글로 넘어감: {p.get('id')}")
                continue
            if ok:
                log(f"게시 확인 완료: {p.get('id')}")
            else:
                log(f"게시 미확인 — 선기록 유지(중복 방지), 화면 수동 확인 필요: {p.get('id')}")
    finally:
        release_lock()


def run_daemon(args):
    """Terminal TCC 상속 상주 루프 (08:00~20:00, 10분 간격 1건씩)."""
    log("데몬 시작 (Terminal TCC 상속 모드, 08:00~20:00 / 10분 간격)")
    while True:
        try:
            args.auto = True
            args.yes = True
            post(args)
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                log("데몬 종료 (KeyboardInterrupt)")
                raise
            log(f"데몬 회차 예외(다음 루프 계속): {e}")
        time.sleep(600)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "calibrate", "list", "post"])
    ap.add_argument("--repo", default=None, help="sungwang-sync 경로")
    ap.add_argument("--auto", action="store_true", help="오늘 due 초안 자동 게시")
    ap.add_argument("--all-due", action="store_true", help="due 전부 (기본 1건)")
    ap.add_argument("--daemon", action="store_true", help="Terminal 상주 루프 (10분 간격)")
    ap.add_argument("--id", default=None, help="특정 draft id 게시")
    ap.add_argument("--test", action="store_true", help="내장 테스트 글")
    ap.add_argument("--photo", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--yes", action="store_true", help="launchd용, 시작 대기 생략")
    ap.add_argument("--jitter", type=int, default=0, help="최대 무작위 지연 초")
    a = ap.parse_args()
    if a.cmd == "check":
        check(repo_root(a.repo))
    elif a.cmd == "calibrate":
        calibrate()
    elif a.cmd == "list":
        list_drafts(repo_root(a.repo))
    elif a.daemon:
        run_daemon(a)
    else:
        post(a)
