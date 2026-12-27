#!/bin/bash
# 순광소식통 launchd 자동 게시 설치/해제
#   bash tools/install-launchd.sh           # 설치
#   bash tools/install-launchd.sh remove    # 해제
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.sungwang.daangn-poster"
DEST="$HOME/Library/LaunchAgents/$LABEL.plist"

if [ "${1:-}" = "remove" ]; then
  launchctl unload "$DEST" 2>/dev/null || true
  rm -f "$DEST"
  echo "해제 완료: $DEST"
  exit 0
fi

PYTHON3="$(command -v python3)"
mkdir -p "$HOME/Library/LaunchAgents"
sed -e "s|__PYTHON3__|$PYTHON3|g" \
    -e "s|__REPO__|$REPO|g" \
    -e "s|__HOME__|$HOME|g" \
    "$REPO/tools/$LABEL.plist" > "$DEST"

launchctl unload "$DEST" 2>/dev/null || true
launchctl load "$DEST"
echo "설치 완료: $DEST"
echo "저장소: $REPO / python: $PYTHON3"
echo "실행 시각: 08:40, 09:20, 12:00, 18:00 (+0~10분 무작위 지연)"
echo "로그: ~/.daangn_mac_poster.log"
echo "주의: 먼저 calibrate 좌표 저장과 손쉬운 사용 허용이 끝나 있어야 한다."
echo "테스트: python3 $REPO/tools/daangn_mac_poster.py post --auto --dry-run"
