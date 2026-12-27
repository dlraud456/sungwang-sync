#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
muse_wake.py — Windows 갤럭시북 / macOS 맥북 공용 뮤즈(`떵이`·`똘이`) 대화창 교대 깨우기

수집·게시 직전에 OS 작업 스케줄러(Windows) / launchd(macOS)로 실행하여
대상 창(떵이 또는 똘이)의 입력창을 클릭하고 "크롬 사용해"를 붙여넣어 Enter를 누릅니다.
(두 크롬 창이 동시에 열려 있어도 시간대를 엇갈려 번갈아 사용 가능!)

권장 교대 시간표:
  - 떵이 (수집 전): 09:25 · 10:05 · 10:25 · 15:25 · 19:25
  - 똘이 (게시/검수 전): 08:35 · 09:15 · 11:55 · 17:55

사용법:
  pip install pyautogui pyperclip
  python3 muse_wake.py calibrate --target ddungi   # 떵이 입력창 좌표 저장
  python3 muse_wake.py calibrate --target ttoli    # 똘이 입력창 좌표 저장
  python3 muse_wake.py wake --target ddungi --dry-run
  python3 muse_wake.py wake --target ddungi        # "크롬 사용해" + Enter
  python3 muse_wake.py wake --target ttoli         # "크롬 사용해" + Enter
"""
import argparse
import datetime
import json
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

COORDS_PATH = Path.home() / ".muse_wake_coords.json"
LOG_PATH = Path.home() / ".muse_wake.log"
DEFAULT_MESSAGE = "크롬 사용해"
LABELS = {
    "ddungi": "떵이(갤럭시북·수집)",
    "ttoli": "똘이(맥북)",
    "ddungyi": "뚱이(맥북)",
}


def log(msg: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def get_pyautogui():
    try:
        import pyautogui
    except ImportError:
        print("pyautogui 없음 → pip install pyautogui pyperclip")
        sys.exit(1)
    pyautogui.FAILSAFE = True  # 마우스를 화면 좌상단 모서리로 밀면 즉시 중단
    pyautogui.PAUSE = 0.25
    return pyautogui


def clipboard_copy(text: str):
    if platform.system() == "Darwin":
        subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        return
    try:
        import pyperclip
        pyperclip.copy(text)
    except ImportError:
        print("pyperclip 없음 → pip install pyperclip")
        sys.exit(1)


def load_coords() -> dict:
    if COORDS_PATH.exists():
        return json.loads(COORDS_PATH.read_text(encoding="utf-8"))
    return {}


def calibrate(target: str):
    pg = get_pyautogui()
    label = LABELS.get(target, target)
    print(f"=== {label} 입력창 좌표 저장 ===")
    print(f"1) 화면에 {label} 뮤즈 대화창(해당 크롬 창)을 보이게 띄워 두세요.")
    input("2) 마우스를 그 창의 '메시지 입력창' 위에 올려두고 Enter: ")
    x, y = pg.position()
    data = load_coords()
    data[target] = {"x": int(x), "y": int(y), "message": DEFAULT_MESSAGE}
    COORDS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"좌표 저장 완료 [{target}]: ({x}, {y}) → {COORDS_PATH}")


def wake(target: str, message: str = None, dry_run: bool = False):
    pg = get_pyautogui()
    data = load_coords()
    if target not in data:
        print(f"좌표 없음 [{target}] → 먼저: python3 muse_wake.py calibrate --target {target}")
        sys.exit(1)
    entry = data[target]
    x, y = entry["x"], entry["y"]
    msg = message or entry.get("message") or DEFAULT_MESSAGE
    paste_mod = "command" if platform.system() == "Darwin" else "ctrl"

    log(f"깨우기 시작 [{target}] (dry_run={dry_run}, msg='{msg}', pos=({x},{y}))")
    time.sleep(random.uniform(0.5, 2.5))

    pg.moveTo(x, y, duration=random.uniform(0.35, 0.7))
    time.sleep(0.3)
    if platform.system() == "Darwin":
        # 창이 2개일 때 첫 클릭은 창 활성화만 먹으므로 2회 클릭(창 활성화 → 입력창 포커스)
        for _ in range(2):
            pg.mouseDown(x, y)
            time.sleep(0.18)
            pg.mouseUp(x, y)
            time.sleep(0.25)
    else:
        pg.click()
    time.sleep(0.4)

    clipboard_copy(msg)
    time.sleep(0.2)
    if platform.system() == "Darwin":
        # 한글 IME에서 pyautogui command+v가 씹히는 문제 방지 → 물리 key code 9 (V)
        subprocess.run(
            ["osascript", "-e", 'tell application "System Events" to key code 9 using command down'],
            check=False,
        )
    else:
        pg.hotkey(paste_mod, "v")
    time.sleep(0.5)

    if dry_run:
        log(f"DRY-RUN 완료 [{target}]: 입력만 하고 Enter는 누르지 않았습니다.")
    else:
        if platform.system() == "Darwin":
            subprocess.run(
                ["osascript", "-e", 'tell application "System Events" to key code 36'],
                check=False,
            )
        else:
            pg.press("enter")
        log(f"전송 완료 [{target}] (Enter 입력됨)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["calibrate", "wake"])
    ap.add_argument("--target", choices=["ddungi", "ttoli", "ddungyi"], required=True, help="대상 뮤즈 창")
    ap.add_argument("--msg", default=None, help="전송할 문구 (기본: 크롬 사용해)")
    ap.add_argument("--dry-run", action="store_true", help="Enter 없이 입력만 테스트")
    args = ap.parse_args()
    if args.cmd == "calibrate":
        calibrate(args.target)
    else:
        wake(args.target, message=args.msg, dry_run=args.dry_run)
