# WorkBuddy Buddy加油站 每日积分自动领取 Skill

每天自动领取 WorkBuddy「Buddy加油站」签到积分（约 +100/天），无需手动点击。
支持 **Windows 与 macOS**，任意装了 WorkBuddy 桌面客户端的电脑都可安装。

## 工作原理

1. 读取 WorkBuddy 桌面客户端保存的本地登录态文件（accessToken），不采集任何额外凭据。
2. 调用官方接口 `POST https://copilot.tencent.com/billing/meter/daily-checkin` 完成签到。
3. 先查 `checkin-status` 判断今日是否已领，避免重复操作。
4. token 过期时自动用 refreshToken 换新重试一次；彻底失效才提示重新登录客户端。

| 平台 | 登录态文件位置 |
|---|---|
| Windows | `%LOCALAPPDATA%\CodeBuddyExtension\Data\Public\auth\workbuddy-desktop.info` |
| macOS | `~/Library/Application Support/CodeBuddyExtension/Data/Public/auth/workbuddy-desktop.info` |
| Linux | `~/.local/share/CodeBuddyExtension/Data/Public/auth/workbuddy-desktop.info` |

可用环境变量 `WORKBUDDY_AUTH_FILE` 覆盖该路径。

## 安装

**Windows**（PowerShell，在 `workbuddy-daily-checkin` 目录内执行）：

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

**macOS / Linux**（在 `workbuddy-daily-checkin` 目录内执行）：

```sh
sh install.sh
```

安装即把整个目录拷到 `~/.workbuddy/skills/workbuddy-daily-checkin/`，与 WorkBuddy 技能市场的 skill 同一机制。

## 验证

```
# 1. 干跑（不联网，确认能找到本地登录态文件）
python -I checkin.py --dry-run

# 2. 手动领取一次
python -I checkin.py

# 3. 查看今日状态
python -I checkin.py --status
```

> Windows 若没有系统 Python，用 WorkBuddy 自带的便携 Python：
> `C:\Users\<你>\.workbuddy\binaries\python\versions\<版本号>\python.exe -I checkin.py`
> （SKILL.md 里已写明这个查找规则，定时任务会自动用对。）

领取成功后，去客户端「Buddy加油站」页面确认积分增加。

## 配置每日 09:00 自动执行

1. 打开 WorkBuddy 客户端 → **定时任务 / 自动化** → 新建。
2. 提示词填：
   ```
   执行 workbuddy-daily-checkin 技能，领取今天的 Buddy加油站每日签到积分，并向我汇报结果。
   ```
3. 关联技能选择 `workbuddy-daily-checkin`。
4. 周期：**每天**，时间 **09:00**。
5. （可选）勾选「推送到微信 / 企业微信」，每天结果会主动通知你。

> 注意：定时任务由 WorkBuddy 客户端调度，**该电脑需要在 09:00 处于开机且客户端运行状态**
> （保持后台即可，无需窗口在前台）。

## 常见问题

- **「accessToken 已过期且刷新失败」**：打开一次 WorkBuddy 客户端重新登录，本地登录态会自动更新，次日自动恢复。accessToken 有效期约 28 天，refreshToken 约 30 天，正常使用下客户端会持续自动刷新，很少遇到。
- **「未找到 WorkBuddy 登录态文件」**：确认本机已安装并登录过 WorkBuddy 桌面客户端；多账号机器可用 `WORKBUDDY_AUTH_FILE` 指定对应文件。
- **接口返回异常业务码**：脚本会把服务端 msg 原样输出，直接反馈给 WorkBuddy 官方客服/社区即可。
- **日志**：`~/.workbuddy/daily-checkin.log`，只记录每次执行结果，不含 token。
