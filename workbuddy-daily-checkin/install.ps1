# WorkBuddy 每日积分自动领取 skill 安装脚本（Windows）
# 用法：在 skill 目录内执行  powershell -ExecutionPolicy Bypass -File install.ps1
# 幂等：重复执行直接覆盖旧版本。

$ErrorActionPreference = "Stop"
$Source = $PSScriptRoot
$Target = Join-Path $env:USERPROFILE ".workbuddy\skills\workbuddy-daily-checkin"

if (-not (Test-Path (Join-Path $Source "SKILL.md"))) {
    Write-Error "当前目录未找到 SKILL.md，请在 skill 目录内运行本脚本。"
    exit 1
}

New-Item -ItemType Directory -Force -Path $Target | Out-Null
Copy-Item -Path (Join-Path $Source "*") -Destination $Target -Recurse -Force

Write-Host "已安装到：$Target" -ForegroundColor Green
Write-Host ""
Write-Host "下一步："
Write-Host "  1. 打开 WorkBuddy 客户端，确认技能列表中出现 workbuddy-daily-checkin"
Write-Host "  2. 手动测试：对 WorkBuddy 说“领取今天的加油站积分”"
Write-Host "  3. 在 WorkBuddy 定时任务中创建每日 09:00 自动执行（见 README.md）"
