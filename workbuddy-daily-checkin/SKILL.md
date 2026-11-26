---
name: workbuddy-daily-checkin
display_name: "Buddy加油站每日积分自动领取"
display_name_en: "WorkBuddy Daily Check-in Credit Claim"
description: "自动领取 WorkBuddy Buddy加油站 每日签到积分"
description_zh: "自动读取 WorkBuddy 桌面客户端登录态，调用官方接口领取 Buddy加油站每日签到积分，支持 Windows/macOS，可配合 WorkBuddy 定时任务每日 09:00 自动执行。"
description_en: "Auto-claim WorkBuddy gas-station daily check-in credits by reusing the desktop client's local login state. Windows/macOS."
version: 1.0.0
visibility: "public"
---

# Buddy加油站每日积分自动领取

本 skill 自动领取 WorkBuddy「Buddy加油站」的每日签到积分（约 +100/天），无需手动点击。
原理：读取本机 WorkBuddy 桌面客户端保存的登录态文件（accessToken），直接调用官方
`/billing/meter/daily-checkin` 接口领取；token 过期时自动用 refreshToken 换新。

## 何时使用

- 用户说「领取加油站积分」「每日签到」「帮我领积分」「自动领积分」「查一下今天签到状态」。
- WorkBuddy 定时任务每日 09:00 触发本 skill。

## 执行步骤

1. **找 Python 解释器**（优先级从高到低）：
   - WorkBuddy 自带便携 Python（任何装有 WorkBuddy 的电脑都有，无需安装）：
     - Windows：`C:\Users\<用户>\.workbuddy\binaries\python\versions\<最新版本>\python.exe`
     - macOS：`~/.workbuddy/binaries/python/versions/<最新版本>/python3`
     - 取版本号数字最大的那个子目录。
   - 找不到则回退到系统 `python`（Windows）或 `python3`（macOS）。

2. **运行脚本**（本 skill 目录下的 `checkin.py`，参数按需选择）：
   ```
   python -I <本skill目录>/checkin.py            # 领取今日积分（默认）
   python -I <本skill目录>/checkin.py --status   # 只查询今日签到状态
   python -I <本skill目录>/checkin.py --dry-run  # 只验证能否找到本地登录态文件，不联网
   ```

3. **解读输出并汇报给用户**（直接转述脚本输出的那行结论即可）：
   - `签到成功，+N 积分` → 告诉用户今天积分已到账。
   - `今天已领取过签到积分` → 告知今日无需重复操作。
   - `失败：accessToken 已过期且刷新失败` → 提示用户**打开一次 WorkBuddy 客户端并重新登录**（登录一次后本地登录态文件会自动更新，次日即可恢复自动领取）。
   - `失败：未找到 WorkBuddy 登录态文件` → 提示用户先安装并登录 WorkBuddy 桌面客户端。

## 注意事项

- 脚本只读取客户端已保存的登录态，**不会**打印、上传或复制 token。
- 接口为 WorkBuddy 客户端内部接口，若某天返回异常业务码（如 code 非 0），把脚本输出的
  msg 原文汇报给用户即可，无需自行重试超过一次。
- 日志：`~/.workbuddy/daily-checkin.log`（仅记录结果，不含 token），便于排查。

## 配合 WorkBuddy 定时任务（推荐 09:00）

在 WorkBuddy 客户端「定时任务 / 自动化」中新建：

- 提示词（prompt）：`执行 workbuddy-daily-checkin 技能，领取今天的 Buddy加油站每日签到积分，并向我汇报结果。`
- 关联技能：`workbuddy-daily-checkin`
- 周期：每天，时间 09:00（rrule：`FREQ=DAILY;BYHOUR=9;BYMINUTE=0`）
- 可勾选「推送到微信 / 企业微信」，领取结果会主动通知你。
