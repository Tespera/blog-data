#!/bin/zsh
# 本机每天跑一次（launchd）：生成 AI 账单，有变化就提交并推送。
# 失败时以非零状态退出，输出写在 launchd 配置的日志里。
set -euo pipefail
cd "${0:A:h}/../.."
PY="${PYTHON:-python3}"
git pull --rebase --quiet
"$PY" ai/scripts/tokens.py > /dev/null
git add ai/tokens.json
git diff --cached --quiet && { echo "$(date '+%F %T') 无变化"; exit 0; }
git commit --quiet -m "ai: 更新 AI 账单"
git push --quiet
echo "$(date '+%F %T') 已推送"
