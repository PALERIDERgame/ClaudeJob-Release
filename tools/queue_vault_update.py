"""Run a delayed vault update after resume generation.

This wrapper keeps the existing status/log files while running the worker in
the current process. Detached background workers proved unreliable in Codex
session paths, which could leave updates permanently stuck at "queued".
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

from update_vault import clean_filename_part


ROOT = Path(__file__).resolve().parents[1]
STATUS_DIR = ROOT / "qa" / "vault_updates"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_payload(json_path: Path) -> dict[str, Any]:
    return json.loads(json_path.read_text(encoding="utf-8-sig"))


def update_base_name(payload: dict[str, Any]) -> str:
    job = payload.get("job", {})
    vault = payload.get("vault", {})
    company = job.get("company") or vault.get("company") or "Unknown Company"
    role = job.get("role_title") or vault.get("role") or "Unknown Role"
    return f"{clean_filename_part(str(company))}_{clean_filename_part(str(role))}"


def write_status(path: Path, status: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")


def build_update_command(args: argparse.Namespace) -> list[str]:
    command = [
        sys.executable,
        str(ROOT / "tools" / "update_vault.py"),
        str(args.json_path),
    ]
    if args.jd_file:
        command.extend(["--jd-file", str(args.jd_file)])
    if args.minimal:
        command.append("--minimal")
    if args.dry_run:
        command.append("--dry-run")
    return command


def run_worker(args: argparse.Namespace) -> int:
    payload = load_payload(args.json_path)
    base_name = update_base_name(payload)
    status_path = STATUS_DIR / f"{base_name}.json"
    log_path = STATUS_DIR / f"{base_name}.log"
    command = build_update_command(args)

    status = {
        "status": "waiting",
        "queued_at": args.queued_at,
        "started_at": None,
        "finished_at": None,
        "delay_seconds": args.delay_seconds,
        "json_path": str(args.json_path),
        "jd_file": str(args.jd_file) if args.jd_file else None,
        "log_path": str(log_path),
        "command": command,
        "exit_code": None,
    }
    write_status(status_path, status)

    time.sleep(max(args.delay_seconds, 0))
    status["status"] = "running"
    status["started_at"] = utc_now()
    write_status(status_path, status)

    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as log_file:
        log_file.write(f"Started: {status['started_at']}\n")
        log_file.write(f"Command: {' '.join(command)}\n\n")
        completed = subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        log_file.write(completed.stdout or "")
        log_file.write(f"\nFinished: {utc_now()}\n")
        log_file.write(f"Exit code: {completed.returncode}\n")

    status["finished_at"] = utc_now()
    status["exit_code"] = completed.returncode
    status["status"] = "succeeded" if completed.returncode == 0 else "failed"
    write_status(status_path, status)
    return completed.returncode


def queue_worker(args: argparse.Namespace) -> int:
    payload = load_payload(args.json_path)
    base_name = update_base_name(payload)
    status_path = STATUS_DIR / f"{base_name}.json"
    log_path = STATUS_DIR / f"{base_name}.log"
    queued_at = utc_now()

    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--worker",
        "--queued-at",
        queued_at,
        str(args.json_path),
        "--delay-seconds",
        str(args.delay_seconds),
    ]
    if args.jd_file:
        command.extend(["--jd-file", str(args.jd_file)])
    if args.minimal:
        command.append("--minimal")
    if args.dry_run:
        command.append("--dry-run")

    status = {
        "status": "queued",
        "queued_at": queued_at,
        "started_at": None,
        "finished_at": None,
        "delay_seconds": args.delay_seconds,
        "json_path": str(args.json_path),
        "jd_file": str(args.jd_file) if args.jd_file else None,
        "log_path": str(log_path),
        "command": command,
        "exit_code": None,
    }
    write_status(status_path, status)

    worker_args = argparse.Namespace(**vars(args))
    worker_args.worker = True
    worker_args.queued_at = queued_at
    result = run_worker(worker_args)
    print(f"completed vault update: {status_path.relative_to(ROOT).as_posix()}")
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Queue a delayed vault update.")
    parser.add_argument("json_path", type=Path, help="Structured tailoring JSON")
    parser.add_argument("--jd-file", type=Path, help="Plain-text or markdown job description file")
    parser.add_argument("--delay-seconds", type=float, default=3.0, help="Seconds to wait before updating the vault")
    parser.add_argument("--minimal", action="store_true", help="Pass --minimal through to update_vault.py")
    parser.add_argument("--dry-run", action="store_true", help="Pass --dry-run through to update_vault.py")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--queued-at", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args()

    args.json_path = args.json_path.resolve()
    if args.jd_file:
        args.jd_file = args.jd_file.resolve()
    args.queued_at = args.queued_at or utc_now()
    return args


def main() -> int:
    args = parse_args()
    if args.worker:
        return run_worker(args)
    return queue_worker(args)


if __name__ == "__main__":
    raise SystemExit(main())
