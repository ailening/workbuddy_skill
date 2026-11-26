#!/bin/sh
# WorkBuddy 每日积分自动领取 skill 安装脚本（macOS / Linux）
# 用法：在 skill 目录内执行  sh install.sh
# 幂等：重复执行直接覆盖旧版本。
set -eu

SRC="$(cd "$(dirname "$0")" && pwd)"
TARGET="$HOME/.workbuddy/skills/workbuddy-daily-checkin"

if [ ! -f "$SRC/SKILL.md" ]; then
    echo "错误：当前目录未找到 SKILL.md，请在 skill 目录内运行本脚本。" >&2
    exit 1
fi

mkdir -p "$TARGET"
rm -rf "$TARGET"
cp -R "$SRC" "$TARGET"

echo "已安装到：$TARGET"
echo ""
echo "下一步："
echo "  1. 打开 WorkBuddy 客户端，确认技能列表中出现 workbuddy-daily-checkin"
echo "  2. 手动测试：对 WorkBuddy 说“领取今天的加油站积分”"
echo "  3. 在 WorkBuddy 定时任务中创建每日 09:00 自动执行（见 README.md）"
