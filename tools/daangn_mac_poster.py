#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
daangn_mac_poster.py — 맥북 일반 크롬 OS 네이티브 입력 게시 테스트
확장 프로그램 / CDP / Playwright 사용 금지.
AppleScript(open) + pbcopy + PyAutoGUI 마우스/키보드만 사용.

사용법:
  pip3 install pyautogui pyperclip   # pyperclip은 선택, 없으면 pbcopy 사용
  python3 ~/daangn_mac_poster.py check      # 환경·권한 확인
  python3 ~/daangn_mac_poster.py calibrate  # 좌표 6곳 저장 (마우스 올려두고 Enter)
  python3 ~/daangn_mac_poster.py post       # 테스트 글 1회 등록
  python3 ~/daangn_mac_poster.py post --photo ~/workspace/your_files/sungwang-thumb/thumb-2026-12-27-news.png

손쉬운 사용 허용 (필수):
  시스템 설정 → 개인정보 보호 및 보안 → 손쉬운 사용
  → 터미널(Terminal) 또는 iTerm, 그리고 Python(python3) 을 켜기
  목록에 없으면 + 버튼으로 /usr/bin/python3 또는 사용 중인 터미널 앱 추가
  허용 후 터미널을 완전히 종료했다가 다시 실행

주의:
  - post 실행 중 30초간 마우스/키보드 건드리지 말 것
  - 차단 문구가 뜨면 재시도 금지, 즉시 중단 (스크립트는 1회만 제출)
  - 크롬 창 크기/위치를 바꾸면 calibrate 다시 할 것
"""
import argparse, json, os, random, subprocess, sys, time
from pathlib import Path

CAFE_URL = "https://cafe.daangn.com/sungwang-sosigt"
COORDS_PATH = Path.home() / ".daangn_mac_coords.json"
TITLE = "[12/27 동네 뉴스] 폭설 여객선 28척 통제·광주~순천 52분 외 3건"
BODY = """[순천]

- 경전선 광주송정~순천 전철화 사업에 국비 999억 원이 확보돼 내년 일부 구간에서 공사가 시작될 예정입니다. 2030년 개통을 목표로 하고, 끝나면 광주역에서 순천역까지 열차 시간이 2시간 32분에서 52분으로 줄어요.
출처: 연합뉴스 (2026-12-27)

[여수]

- 관문동 동백노인복지관이 2027년 1월 4일부터 회원 등록과 자율이용시설 개방을 시작합니다. 평생학습과 건강증진, 여가문화 프로그램, 경로식당은 차례로 운영될 예정이에요.
출처: 전남일보 (2026-12-26)

[순천·광양·여수]

- 12월 27일 오전 9시 기준 여객선 21개 항로 28척의 운항이 중단되고 도로 8곳 통행이 제한됐습니다. 순천·광양·여수에 대설특보는 없지만 동부 남해안에는 12월 28일 오전까지 1~3㎝ 눈이 더 올 수 있어 눈길 운전에 조심하셔야 해요.
출처: 연합뉴스 (2026-12-27)

- 전남권역 응급의료기관 38곳에 12월 29일까지 구급스마트시스템 개선 프로그램이 설치됩니다. 119구급대 이송 요청 알림과 응급실 가용병상 조회가 가능해져 환자 상태와 병상 정보를 더 빨리 나눌 수 있어요.
출처: 전남일보 (2026-12-26)

- 순천역과 여수엑스포역을 중심으로 여수·순천·광양을 연결하는 광역급행버스 5개 노선이 추진됩니다. 내년에는 대중교통 지원제도를 통합한 남도패스를 도입하고 환승 혜택도 단계적으로 맞출 계획이에요.
출처: 연합뉴스 (2026-12-27)"""

POINTS = [
    ("write_btn", "① 글쓰기 버튼 (카페 홈)"),
    ("board_news", "② 게시판 선택 항목 '📰 동네 뉴스·수다방' (글쓰기 화면에서 게시판 드롭다운을 연 상태)"),
    ("title_input", "③ 제목 칸"),
    ("body_input", "④ 본문 칸"),
    ("photo_btn", "⑤ 사진 첨부 버튼 (선택, 없으면 s 입력해 건너뛰기)"),
    ("submit_btn", "⑥ 등록 버튼"),
]

def pause(lo=1.5, hi=2.5):
    time.sleep(random.uniform(lo, hi))

def get_pyautogui():
    try:
        import pyautogui
        pyautogui.FAILSAFE = True  # 마우스를 화면 모서리로 밀면 중단
        pyautogui.PAUSE = 0.3
        return pyautogui
    except ImportError:
        print("pyautogui 없음 → pip3 install pyautogui")
        sys.exit(1)

def clipboard_copy(text: str):
    try:
        import pyperclip
        pyperclip.copy(text)
    except ImportError:
        subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)

def check():
    print(f"python: {sys.executable}")
    try:
        import pyautogui; print("pyautogui: OK", pyautogui.size())
    except Exception as e:
        print("pyautogui: 없음/오류", e, "→ pip3 install pyautogui")
    try:
        import pyperclip; print("pyperclip: OK")
    except ImportError:
        print("pyperclip: 없음 (pbcopy 사용, 문제 없음)")
    print("pbcopy:", "OK" if subprocess.run(["which","pbcopy"],capture_output=True).returncode==0 else "없음")
    print("\n손쉬운 사용 허용 확인:")
    print("  시스템 설정 → 개인정보 보호 및 보안 → 손쉬운 사용")
    print("  → 터미널(Terminal/iTerm)과 Python을 켜기. 목록에 없으면 + 로 추가.")
    print("  허용 후 터미널 완전 종료 후 재실행.")
    print(f"\n좌표 파일: {COORDS_PATH} ({'있음' if COORDS_PATH.exists() else '없음 — calibrate 먼저'})")

def calibrate():
    pg = get_pyautogui()
    subprocess.run(["open","-a","Google Chrome",CAFE_URL])
    print("크롬을 열었습니다. 로그인 상태와 창 위치를 고정하세요.")
    print("각 항목마다 마우스를 해당 위치에 올려두고 터미널로 돌아와 Enter (사진은 s+Enter로 건너뛰기)")
    coords = {}
    if COORDS_PATH.exists():
        coords = json.loads(COORDS_PATH.read_text())
    for key, label in POINTS:
        ans = input(f"\n{label} 에 마우스 올려두고 Enter: ").strip().lower()
        if ans == "s":
            coords.pop(key, None); print("  건너뜀"); continue
        x, y = pg.position()
        coords[key] = [int(x), int(y)]
        print(f"  저장: {key} = ({x}, {y})")
    COORDS_PATH.write_text(json.dumps(coords, ensure_ascii=False, indent=2))
    print(f"\n좌표 저장 완료: {COORDS_PATH}")
    print(json.dumps(coords, ensure_ascii=False, indent=2))

def click(pg, coords, key):
    if key not in coords:
        print(f"좌표 없음: {key} → calibrate 다시 실행"); sys.exit(1)
    x, y = coords[key]
    pg.moveTo(x, y, duration=random.uniform(0.4, 0.8))
    pause(0.3, 0.6)
    pg.click()
    pause()

def paste(pg, text):
    clipboard_copy(text)
    pause(0.3, 0.6)
    pg.hotkey("command", "v")
    pause()

def post(photo=None):
    pg = get_pyautogui()
    if not COORDS_PATH.exists():
        print("좌표 파일 없음 → 먼저: python3 ~/daangn_mac_poster.py calibrate"); sys.exit(1)
    coords = json.loads(COORDS_PATH.read_text())
    print("5초 뒤 시작합니다. 마우스/키보드 건드리지 마세요. (중단: 마우스를 화면 좌상단 모서리로)")
    time.sleep(5)
    subprocess.run(["open","-a","Google Chrome",CAFE_URL])
    pause(2.0, 2.5)
    click(pg, coords, "write_btn")
    # 게시판 드롭다운이 열려 있어야 board_news 좌표가 맞음.
    # 드롭다운을 여는 클릭이 따로 필요하면 calibrate에서 board_news를
    # '드롭다운 연 상태의 항목' 위치로 저장하고, 아래 한 줄을 활성화할 것.
    click(pg, coords, "board_news")
    click(pg, coords, "title_input")
    paste(pg, TITLE)
    click(pg, coords, "body_input")
    if photo and "photo_btn" in coords:
        click(pg, coords, "photo_btn")
        pause()
        pg.hotkey("command", "shift", "g")  # Finder 이동
        pause(0.8, 1.2)
        clipboard_copy(str(Path(photo).expanduser()))
        pg.hotkey("command", "v"); pause(0.5, 0.8)
        pg.press("enter"); pause()
        pg.press("enter"); pause()  # 파일 선택 확정
        click(pg, coords, "body_input")
    paste(pg, BODY)
    print("등록 버튼 클릭 — 딱 1회만 제출합니다.")
    click(pg, coords, "submit_btn")
    pause(2.0, 2.5)
    print("제출 완료. 화면에서 성공/차단 문구를 확인하세요.")
    print("차단 문구가 떴으면 재시도하지 말고 문구 원문을 보고하세요.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check","calibrate","post"])
    ap.add_argument("--photo", default=None)
    a = ap.parse_args()
    {"check": check, "calibrate": calibrate, "post": lambda: post(a.photo)}[a.cmd]()
