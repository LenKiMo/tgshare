#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TGShare 探活守护：/status 无响应则拉起 server；可选深检（真实往返 /dialogs）。

设计（部署层守护，替代"AtLogOn + RestartOnFailure"）：
  - 任务计划触发器 / guard_loop 常驻循环每 60s 调用一次
  - 浅探活：`/status` 返回 HTTP 200 视为进程健康
  - 深探活（deep=True）：再打一次 `/dialogs` 做真实往返 Telegram。
    只有 /status 会骗人 —— auth key 作废后 `authed` 仍为 true、浅探活照样报"正常"
    （2026-11 实测静默失效 23 小时）。深检失败写日志 + tgpush 告警，
    同一故障只报一次，恢复后自动复位。

用法：
  pythonw.exe guard.py            # 浅探活（默认）
  pythonw.exe guard.py --deep     # 浅 + 深探活
退出码：0 = 健康或已拉起；1 = 拉起失败；2 = 进程在但深检失败（只告警，不重启）
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
FAIL_FLAG = BASE / ".deep_fail.json"


def _cfg() -> dict:
    try:
        return json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def is_alive(port: int, timeout: float = 4.0) -> bool:
    """/status 返回 HTTP 200 视为进程健康。"""
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/status", timeout=timeout
        ) as r:
            return r.status == 200
    except Exception:
        return False


def deep_check(port: int, token: str, timeout: float = 25.0):
    """真实往返：/dialogs 能拉到聊天列表才算通（auth key 作废时它返回 500）。"""
    if not token:
        return True, "no-token-skip"
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/dialogs?token={token}", timeout=timeout
        ) as r:
            head = r.read(1)
            return (r.status == 200 and head in (b"[", b"{")), f"HTTP {r.status}"
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, type(e).__name__


def push(subject: str, text: str) -> None:
    """经本机 tgpush（Bot API 直发）推一条告警；失败只打印，不影响守护。"""
    tp = Path(os.environ.get("LOCALAPPDATA", "")) / "hermes" / "scripts" / "tgpush.py"
    if not tp.exists():
        print(f"guard: 找不到 tgpush({tp})，跳过告警", flush=True)
        return
    try:
        subprocess.run(
            [sys.executable, str(tp), "-s", subject, text],
            timeout=40,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as e:
        print(f"guard: 告警发送失败 {type(e).__name__}: {e}", flush=True)


def _read_flag():
    try:
        return json.loads(FAIL_FLAG.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_flag(kind: str) -> None:
    try:
        FAIL_FLAG.write_text(
            json.dumps({"kind": kind, "ts": time.strftime("%Y-%m-%d %H:%M:%S")}),
            encoding="utf-8",
        )
    except OSError:
        pass


def _clear_flag() -> None:
    try:
        FAIL_FLAG.unlink()
    except OSError:
        pass


def start_server() -> bool:
    """分离拉起 server.py（无窗口，脱离调用者进程树）。"""
    pyw = BASE / ".venv" / "Scripts" / "pythonw.exe"
    exe = str(pyw) if pyw.exists() else sys.executable
    try:
        subprocess.Popen(
            [exe, str(BASE / "server.py")],
            cwd=str(BASE),
            creationflags=(
                subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            ),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception as e:
        print(f"guard: 拉起失败 {e}", flush=True)
        return False


def main(deep: bool = False) -> int:
    cfg = _cfg()
    port = int(cfg.get("port", 8787))

    if not is_alive(port):
        # 二次确认防竞态（两个触发几乎同时到达时不重复拉起）
        time.sleep(1)
        if not is_alive(port):
            print(f"guard: 中继 127.0.0.1:{port} 无响应，拉起 server", flush=True)
            return 0 if start_server() else 1
        return 0

    if not deep:
        return 0  # 浅探活通过，无事发生

    ok, detail = deep_check(port, str(cfg.get("auth_token", "")))
    if ok:
        if _read_flag():
            _clear_flag()
            print(f"guard: 深检恢复（{detail}）", flush=True)
        return 0

    kind = f"dialogs:{detail}"
    prev = _read_flag()
    if prev and prev.get("kind") == kind:
        return 2  # 同一故障已告警过，不重复打扰

    _write_flag(kind)
    print(
        f"guard: 深检失败 {detail} —— 中继进程活着但发不出消息（auth key 作废？）",
        flush=True,
    )
    push(
        "[TGShare] 中继失效",
        f"中继进程正常但真实往返失败（{detail}）。\n"
        f"tgshare 现在发不出任何消息，常见原因是 auth key 被 Telegram 作废（AuthKeyDuplicated）。\n"
        f"处理：停 server → 删 tgshare.session → 跑 login2.py 重新登录。",
    )
    return 2


if __name__ == "__main__":
    sys.exit(main(deep="--deep" in sys.argv))