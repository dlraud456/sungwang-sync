#!/bin/bash
set -u
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

# 크롬을 앞으로 띄운 뒤 똘이·뚱이 두 창에 순서대로 '크롬 사용해' 전송
open -a "Google Chrome"
sleep 1.5
python3 "$HOME/sungwang-sync/tools/muse_wake.py" wake --target ttoli
sleep 1.5
python3 "$HOME/sungwang-sync/tools/muse_wake.py" wake --target ddungyi
