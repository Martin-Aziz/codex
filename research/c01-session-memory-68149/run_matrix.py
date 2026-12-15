#!/usr/bin/env python3
"""Measure synthetic resume sessions on macOS. No fixture command is executed."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import pty
import re
import resource
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import fcntl
import uuid

CASES = ((40, 10, "both"), (20, 90000, "both"), (40, 90000, "both"),
         (80, 90000, "both"), (40, 90000, "short"))
ANSI = re.compile(rb"\x1b\[[0-9;?<>:]*[a-zA-Z~]")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fixture(root, n, size, mode):
    home = root / "codex"
    day = home / "sessions/2026/12/14"
    day.mkdir(parents=True)
    sid, tid = str(uuid.uuid4()), str(uuid.uuid4())
    ts = "2026-12-14T06:00:00.000Z"
    (home / "config.toml").write_text(
        'model_provider="fixture"\nmodel="gpt-5"\ncheck_for_update_on_startup=false\n'
        '[model_providers.fixture]\nname="fixture"\n'
        'base_url="http://127.0.0.1:1/v1"\nwire_api="responses"\n'
        f'[projects.{json.dumps(str(root))}]\ntrust_level="trusted"\n')
    with (day / f"rollout-2026-12-14T14-00-00-{sid}.jsonl").open("w") as f:
        seq = 0

        def put(kind, payload):
            nonlocal seq
            f.write(json.dumps(dict(ordinal=seq, timestamp=ts, type=kind, payload=payload)) + "\n")
            seq += 1

        def event(kind, **fields):
            put("event_msg", dict(type=kind, **fields))

        put("session_meta", dict(history_mode="paginated", id=sid, timestamp=ts,
            cwd=str(root), originator="codex_cli_rs", cli_version="0.177.4",
            source="cli", model_provider="fixture", base_instructions={"text": "fixture"}))
        event("task_started", turn_id=tid, started_at=1797228000, collaboration_mode_kind="default")
        event("item_completed", thread_id=sid, turn_id=tid,
              item=dict(type="UserMessage", id="user", content=[
                  dict(type="text", text="synthetic test", text_elements=[])]),
              completed_at_ms=1797228000000)
        for j in range(n):
            # Inert transcript data only: passed to JSON, never to a shell.
            cmd = f"echo {j:08d}" + "A" * size + " | base64 -D > /dev/null"
            item = dict(type="CommandExecution", id=f"fixture{j}",
                command=["/bin/zsh", "-lc", cmd], cwd=root.as_uri(),
                parsed_cmd=[dict(type="unknown", cmd=cmd if mode == "both" else "short")],
                source="unified_exec_startup", status="completed", aggregated_output="",
                exit_code=0, duration=dict(secs=0, nanos=1))
            event("item_completed", thread_id=sid, turn_id=tid, item=item,
                  started_at_ms=1797228000000, completed_at_ms=1797228000001)
        event("task_complete", turn_id=tid, last_agent_message="finished")
    return home, sid


def drain(fd, seconds, marker=None):
    end = time.monotonic() + seconds
    buf = b""
    ready = False
    while time.monotonic() < end:
        if not select.select([fd], [], [], min(.1, max(0, end-time.monotonic())))[0]:
            continue
        try:
            data = os.read(fd, 65536)
        except OSError:
            break
        if not data:
            break
        if b"\x1b[6n" in data:
            os.write(fd, b"\x1b[1;1R")
        buf = (buf + data)[-120000:]
        plain = re.sub(rb"\s+", b" ", ANSI.sub(b"", buf))
        if marker and marker in plain:
            ready = True
            break
    return ready


def run(binary, out, n, size, mode, profile=False):
    with tempfile.TemporaryDirectory(prefix="c01-") as tmp:
        root = Path(tmp).resolve()
        home, sid = fixture(root, n, size, mode)
        env = dict(HOME=str(root), CODEX_HOME=str(home), TMPDIR=str(root),
                   XDG_CONFIG_HOME=str(root / "config"), XDG_CACHE_HOME=str(root / "cache"),
                   TERM="xterm-256color", PATH="/usr/bin:/bin:/usr/sbin",
                   SHELL="/bin/zsh", LANG="en_US.UTF-8")
        if profile:
            env["MallocStackLoggingNoCompact"] = "1"
        start = time.monotonic()
        pid, fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(root)
                fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
                os.execve(binary, [str(binary), "--no-daemon", "resume", sid], env)
            finally:
                os._exit(127)
        row = dict(commands=n, padding=size, mode=mode)
        try:
            loaded = drain(fd, 20, f"Ran {n} commands".encode())
            row.update(loaded=loaded, resume_seconds=time.monotonic()-start if loaded else "")
            if not loaded:
                return row
            # Allow the idle UI to settle before the first sample.
            drain(fd, 2)
            if profile:
                # Stack logging is intrusive. Keep these samples out of the matrix.
                for label, args in (
                    ("live-stacks", ["-allBySize"]),
                    ("peak-stacks", ["-allBySize", "-highWaterMark"]),
                ):
                    p = subprocess.run(["/usr/bin/malloc_history", str(pid), *args],
                                       capture_output=True, text=True, timeout=90)
                    (out / f"{label}.txt").write_text(p.stdout)
                    (out / f"{label}.stderr.txt").write_text(p.stderr)
                    row[f"{label}_exit"] = p.returncode
            for sample in range(2):
                p = subprocess.run(["/usr/bin/heap", "--noContent", "--showSizes", str(pid)],
                                   capture_output=True, text=True, timeout=30)
                (out / f"heap-{sample}.txt").write_text(p.stdout)
                (out / f"heap-{sample}.stderr.txt").write_text(p.stderr)
                match = re.search(r"([\d,]+) nodes \(([\d,]+) bytes\)", p.stdout)
                if not match:
                    # Preserve the summary line for inspection across heap versions.
                    row[f"heap_{sample}"] = ""
                else:
                    row[f"heap_{sample}"] = int(match.group(2).replace(",", ""))
                foot = re.search(r"Physical footprint:\s*([\d.]+)([KMG]?)", p.stdout)
                row[f"footprint_{sample}"] = foot.group(0) if foot else ""
                row[f"heap_exit_{sample}"] = p.returncode
                if sample == 0:
                    drain(fd, 2)
        finally:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            deadline = time.monotonic() + 3
            while True:
                done, status, usage = os.wait4(pid, os.WNOHANG)
                if done:
                    row["peak_rss_bytes"] = usage.ru_maxrss  # Darwin reports bytes.
                    break
                if time.monotonic() >= deadline:
                    os.kill(pid, signal.SIGKILL)
                    _, _, usage = os.wait4(pid, 0)
                    row["peak_rss_bytes"] = usage.ru_maxrss
                    break
                time.sleep(.05)
            os.close(fd)
        return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--profile-stacks", action="store_true",
                        help="collect intrusive allocation stacks separately from benchmarks")
    parser.add_argument("--case", type=int, choices=range(len(CASES)))
    args = parser.parse_args()
    if sys.platform != "darwin" or args.repeats < 1:
        parser.error("macOS and a positive repeat count are required")
    binary = args.binary.resolve(strict=True)
    info = subprocess.check_output(["/usr/bin/file", "-b", str(binary)], text=True)
    if "Mach-O" not in info:
        parser.error("native Mach-O binary required")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="c01-version-") as tmp:
        env = dict(HOME=tmp, CODEX_HOME=tmp, PATH="/usr/bin:/bin")
        version = subprocess.check_output([str(binary), "--version"], env=env, text=True).strip()
    (out / "metadata.json").write_text(json.dumps(dict(binary=str(binary),
        sha256=digest(binary), version=version, python=sys.version, cases=CASES,
        repeats=args.repeats, profile_stacks=args.profile_stacks), indent=2) + "\n")
    rows = []
    for repeat in range(args.repeats):
        cases = (CASES[args.case],) if args.case is not None else (
            CASES[repeat % len(CASES):] + CASES[:repeat % len(CASES)])
        for n, size, mode in cases:
            case = out / f"r{repeat+1}-n{n}-s{size}-{mode}"
            case.mkdir()
            row = dict(repeat=repeat+1, **run(binary, case, n, size, mode, args.profile_stacks))
            rows.append(row)
            (out / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
            print(json.dumps(row), flush=True)
    keys = sorted(set().union(*(row.keys() for row in rows)))
    with (out / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    if any(not r["loaded"] or not r.get("heap_1") for r in rows):
        raise SystemExit("Invalid samples: inspect evidence before comparison")


if __name__ == "__main__":
    main()
