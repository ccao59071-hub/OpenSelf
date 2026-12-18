#!/usr/bin/env python3
"""对照 Codex 诊断、共享服务和当前交互界面。Python 3.11，无第三方依赖。

只执行版本与诊断命令。doctor 本身会进行网络连通性检查。
在目标 Codex 界面打开 /daemon，另开同环境的终端传入 --ui。
观察不明确时省略 --ui。工具不读取对话，也不启动或重启服务。
命令说明见 https://learn.chatgpt.com/docs/developer-commands?surface=cli
"""

import argparse
import json
import re
import subprocess
from collections import Counter


UI_STATES = {"unknown": "未观察", "connected": "已连接", "disconnected": "未连接"}
ERRORS = {
    "missing": "找不到 Codex",
    "timeout": "查询超时",
    "unavailable": "命令未成功，状态未知",
    "invalid": "无法识别输出，状态未知",
}
STATES = {
    "ok": "通过", "warning": "有警告", "fail": "有失败",
    "running": "运行中", "notRunning": "未运行", "stopped": "已停止",
    **ERRORS,
}


def cli_version(raw):
    match = re.fullmatch(r"codex-cli (\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?)", raw.strip(), re.ASCII)
    if not match:
        raise ValueError
    return {"status": "ok", "version": match[1]}


def doctor(raw):
    report = json.loads(raw)
    checks = report["checks"]
    if not isinstance(checks, dict) or not checks:
        raise ValueError
    totals = Counter(check["status"] for check in checks.values())
    levels = ("ok", "warning", "fail")
    if set(totals).difference(levels):
        raise ValueError
    worst = next(level for level in reversed(levels) if totals[level])
    if report["overallStatus"] != worst:
        raise ValueError
    return {"status": worst, "counts": {level: totals[level] for level in levels}}


def daemon(raw):
    status = json.loads(raw)["status"]
    if status not in ("running", "notRunning", "stopped"):
        raise ValueError
    return {"status": status}


def probe(command, parse, timeout):
    """不转发 stderr、检查详情、未知字段、命令异常或原始状态文字。"""
    try:
        result = subprocess.run(
            ["codex", *command], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=timeout, check=False,
        )
    except FileNotFoundError:
        return {"status": "missing"}
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except OSError:
        return {"status": "unavailable"}

    # doctor 检查失败时仍然返回完整的 JSON，退出码为 1。
    failed_report = parse is doctor and result.returncode == 1
    if result.returncode and not failed_report:
        return {"status": "unavailable"}
    try:
        summary = parse(result.stdout.decode("utf-8"))
    except (KeyError, TypeError, ValueError, RecursionError):
        return {"status": "invalid"}
    if failed_report and summary["status"] != "fail":
        return {"status": "invalid"}
    return summary


def describe(report):
    cli, checks, server = report["cli"], report["doctor"], report["daemon"]
    print("Codex", cli.get("version", STATES[cli["status"]]))
    if "counts" in checks:
        counts = checks["counts"]
        print(f'诊断  {counts["ok"]} 通过，{counts["warning"]} 警告，{counts["fail"]} 失败')
    else:
        print("诊断 ", STATES[checks["status"]])
    print("本地共享服务 ", STATES[server["status"]])
    print("当前交互界面（手动观察） ", UI_STATES[report["ui"]])
    if report["ui"] == "unknown":
        print("在目标界面输入 /daemon 查看连接。仅凭诊断和服务状态无法判断。")
    elif report["ui"] == "disconnected":
        print("在目标界面查看 /warnings 和启动参数，确认是否选择了内嵌模式。")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="退出码 0 表示查询未发现异常，界面可能未观察。1 表示有异常或提示，2 表示查询不完整。",
    )
    parser.add_argument("--ui", choices=UI_STATES, default="unknown", help="手动核对的界面连接状态")
    parser.add_argument("--json", action="store_true", help="仅输出脱敏的 JSON 摘要")
    parser.add_argument("--timeout", type=int, default=60, help="每条命令超时秒数，默认 60")
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 300:
        parser.error("--timeout 取值为 1 至 300")
    report = {
        "cli": probe(["--version"], cli_version, args.timeout),
        "doctor": probe(["doctor", "--json"], doctor, args.timeout),
        "daemon": probe(["app-server", "daemon", "version"], daemon, args.timeout),
        "ui": args.ui,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        describe(report)
    if any(report[part]["status"] in ERRORS for part in ("cli", "doctor", "daemon")):
        return 2
    if report["doctor"]["status"] != "ok" or report["daemon"]["status"] != "running" or args.ui == "disconnected":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
