#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
WorkBuddy Buddy加油站 每日积分自动领取脚本（跨平台，仅标准库）

- 读取 WorkBuddy 桌面客户端本地登录态（accessToken），调用官方接口领取每日签到积分。
- token 失效时自动用 refreshToken 换新并重试一次。
- 输出简短结果文本，供 WorkBuddy 定时任务会话汇报给用户。
- 不在输出中打印任何 token。

用法：
  python -I checkin.py             # 正常领取
  python -I checkin.py --dry-run   # 只定位并读取本地凭据，验证路径（不联网）
  python -I checkin.py --status    # 只查询今日签到状态

环境变量：
  WORKBUDDY_AUTH_FILE  覆盖凭据文件路径（默认按平台自动查找）
"""

import json
import os
import platform
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

API_BASE = "https://copilot.tencent.com"
CHECKIN_STATUS_PATH = "/billing/meter/checkin-status"
DAILY_CHECKIN_PATH = "/billing/meter/daily-checkin"
TOKEN_REFRESH_PATH = "/v2/plugin/auth/token/refresh"
DEFAULT_DOMAIN = "www.workbuddy.cn"
DEFAULT_HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "workbuddy-daily-checkin-skill/1.0",
}
TIMEOUT_SECONDS = 30
TOKEN_EXPIRY_WARNING_HOURS = 48
LOG_RETENTION_DAYS = 7


def find_auth_file() -> Path:
    """按平台定位 WorkBuddy 客户端本地凭据文件。"""
    override = os.environ.get("WORKBUDDY_AUTH_FILE", "").strip()
    if override:
        return Path(override).expanduser()

    system = platform.system()
    home = Path.home()
    rel = Path("CodeBuddyExtension") / "Data" / "Public" / "auth" / "workbuddy-desktop.info"
    if system == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
    elif system == "Darwin":
        base = home / "Library" / "Application Support"
    else:  # Linux
        base = home / ".local" / "share"
    return base / rel


def find_bundled_python() -> str:
    """定位 WorkBuddy 自带的便携 Python（定时任务里调用本脚本时优先使用它）。"""
    system = platform.system()
    home = Path.home()
    versions_dir = home / ".workbuddy" / "binaries" / "python" / "versions"
    if versions_dir.is_dir():
        for ver in sorted(versions_dir.iterdir(), reverse=True):
            candidate = ver / ("python.exe" if system == "Windows" else "python3")
            if candidate.is_file():
                return str(candidate)
    return ""


def load_auth(auth_file: Path) -> dict:
    if not auth_file.is_file():
        raise FileNotFoundError(
            f"未找到 WorkBuddy 登录态文件：{auth_file}\n"
            "请确认已安装并登录过 WorkBuddy 桌面客户端；"
            "或设置环境变量 WORKBUDDY_AUTH_FILE 指向该文件。"
        )
    data = json.loads(auth_file.read_text(encoding="utf-8"))
    auth = data.get("auth") or {}
    uid = (data.get("account") or {}).get("uid") or (data.get("accounts") or [{}])[0].get("uid")
    token = auth.get("accessToken") or ""
    if not token or not uid:
        raise ValueError("凭据文件缺少 accessToken 或 uid，可能尚未登录 WorkBuddy 客户端")
    return {
        "token": token,
        "refresh_token": auth.get("refreshToken") or "",
        "uid": uid,
        "domain": auth.get("domain") or DEFAULT_DOMAIN,
        "expires_at_ms": auth.get("expiresAt") or 0,
    }


def post(path: str, auth: dict, body: dict = None, headers: dict = None, timeout: int = TIMEOUT_SECONDS):
    """调用 WorkBuddy 后端接口。返回 (http_status, parsed_json_or_text)。"""
    req_headers = {
        **DEFAULT_HEADERS,
        "Authorization": f"Bearer {auth['token']}",
        "X-User-Id": auth["uid"],
        "X-Domain": auth["domain"],
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(
        API_BASE + path,
        data=json.dumps(body or {}).encode("utf-8"),
        headers=req_headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, _parse_body(resp.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, _parse_body(e.read())
        except Exception:
            return e.code, None
    except urllib.error.URLError as e:
        return 0, f"网络错误：{getattr(e, 'reason', str(e))}"


def _parse_body(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return raw.decode("utf-8", "replace")


def is_token_invalid(status: int, body) -> bool:
    if status == 401:
        return True
    if isinstance(body, dict):
        err = str(body.get("error", "")).lower()
        code = body.get("code")
        msg = str(body.get("msg", "")).lower()
        if err == "invalid_token" or "登录态" in msg:
            return True
        # 业务信封里 401 语义
        if code in (401, 6005) and "登录" in msg:
            return True
    return False


def refresh_access_token(auth: dict) -> bool:
    """用 refreshToken 换新 accessToken，原地更新 auth。"""
    if not auth.get("refresh_token"):
        return False
    req_headers = {**DEFAULT_HEADERS, "X-Refresh-Token": auth["refresh_token"]}
    req = urllib.request.Request(API_BASE + TOKEN_REFRESH_PATH, data=b"{}", headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False
    new_auth = (body.get("data") or {}).get("data") or body.get("data")
    if not isinstance(new_auth, dict) or not new_auth.get("accessToken"):
        return False
    auth["token"] = new_auth["accessToken"]
    if new_auth.get("refreshToken"):
        auth["refresh_token"] = new_auth["refreshToken"]
    now_ms = int(time.time() * 1000)
    auth["expires_at_ms"] = new_auth.get("expiresAt") or (now_ms + (new_auth.get("expiresIn") or 0) * 1000)
    return True


def extract_result(body) -> str:
    """从成功响应里尽量提取积分/连签信息，提取不到就返回空串。"""
    if not isinstance(body, dict):
        return ""
    data = body.get("data")
    if isinstance(data, dict):
        credit = data.get("credit") or data.get("reward_credit") or data.get("credits") or data.get("points") or data.get("today_credit")
        streak = data.get("streak_days") or data.get("consecutive") or data.get("sign_days")
        parts = []
        if credit:
            parts.append(f"+{credit} 积分")
        if streak:
            parts.append(f"连签 {streak} 天")
        return "，".join(parts)
    if isinstance(data, (int, float)):
        return f"+{data} 积分"
    return ""


def log_result(auth: dict, text: str, ok: bool) -> None:
    """追加写本地日志（不含 token），保留最近 7 天。"""
    try:
        log_file = Path.home() / ".workbuddy" / "daily-checkin.log"
        log_file.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"{ts} uid={auth.get('uid', '?')} ok={ok} | {text}\n")
        cutoff = time.time() - LOG_RETENTION_DAYS * 86400
        if log_file.stat().st_mtime > cutoff:
            lines = log_file.read_text(encoding="utf-8").splitlines()
            kept = [ln for ln in lines if not ln.startswith(
                datetime.fromtimestamp(cutoff).strftime("%Y-%m-%d"))]
            # 仅当文件很大时做简单滚动，避免频繁重写
            if len(kept) < len(lines) * 0.5 and log_file.stat().st_size > 64 * 1024:
                log_file.write_text("\n".join(kept[-2000:]) + "\n", encoding="utf-8")
    except Exception:
        pass  # 日志失败不影响主流程


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    status_only = "--status" in sys.argv

    auth_file = find_auth_file()
    try:
        auth = load_auth(auth_file)
    except Exception as e:
        print(f"失败：{e}")
        return 1

    remaining_days = (auth.get("expires_at_ms", 0) - time.time() * 1000) / 86400000
    if dry_run:
        bundled = find_bundled_python()
        print(f"[dry-run] 凭据文件：{auth_file}")
        print(f"[dry-run] uid={auth['uid']} domain={auth['domain']}")
        print(f"[dry-run] accessToken 剩余有效期约 {remaining_days:.1f} 天")
        if bundled:
            print(f"[dry-run] 自带 Python：{bundled}")
        print("路径检查通过。")
        return 0

    if remaining_days < 0.5:
        # token 已过期，先尝试刷新
        if not refresh_access_token(auth):
            print("失败：accessToken 已过期且刷新失败，请在 WorkBuddy 客户端重新登录一次。")
            log_result(auth, "token expired, refresh failed", ok=False)
            return 1

    for attempt in (1, 2):
        if status_only:
            status, body = post(CHECKIN_STATUS_PATH, auth)
            if is_token_invalid(status, body):
                if attempt == 1 and refresh_access_token(auth):
                    continue
                print("失败：accessToken 已过期且刷新失败，请在 WorkBuddy 客户端重新登录一次。")
                log_result(auth, "status: token expired, refresh failed", ok=False)
                return 1
            if isinstance(body, dict) and body.get("code") == 0:
                data = body.get("data") or {}
                already = (
                    bool(data.get("today_checked_in"))
                    or bool(data.get("checked_in"))
                    or bool(data.get("claimed"))
                    or not bool((data.get("action_button") or {}).get("show"))
                )
                if already:
                    print("今天已领取过签到积分，无需重复操作。")
                    return 0
                print(f"今日尚未签到。可执行不带参数的默认命令完成领取。原始状态：{json.dumps(data, ensure_ascii=False)}")
                return 0
            if isinstance(body, dict):
                print(f"状态查询失败（code={body.get('code')}）：{body.get('msg', body)}")
            else:
                print(f"状态查询失败（http={status}）：{body}")
            return 1

        status, body = post(DAILY_CHECKIN_PATH, auth)
        if is_token_invalid(status, body):
            if attempt == 1 and refresh_access_token(auth):
                continue
            print("失败：accessToken 已过期且刷新失败，请在 WorkBuddy 客户端重新登录一次。")
            log_result(auth, "checkin: token expired, refresh failed", ok=False)
            return 1
        if isinstance(body, dict) and body.get("code") == 0:
            detail = extract_result(body)
            if status == 200:
                print(f"签到成功{('，' + detail) if detail else ''}。" +
                      (f"（accessToken 剩余约 {remaining_days:.0f} 天）" if remaining_days < TOKEN_EXPIRY_WARNING_HOURS / 24 else ""))
            else:
                print(f"签到请求异常（http={status}）：{body}")
            log_result(auth, f"checkin http={status} body=success" , ok=True)
            return 0 if status == 200 else 1
        if isinstance(body, dict):
            msg = body.get("msg") or body.get("error") or "未知错误"
            print(f"签到失败（code={body.get('code')}）：{msg}")
        else:
            print(f"签到失败（http={status}）：{body}")
        log_result(auth, f"checkin failed http={status}", ok=False)
        return 1


if __name__ == "__main__":
    sys.exit(main())
