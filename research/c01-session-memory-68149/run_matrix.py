#!/usr/bin/env python3
"""Repeat the synthetic macOS reproducer from openai/codex#68149.

Review the original repro.py before use. This runner does not create sessions
itself and must not be used with real session data.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import time

CASES = (
    (40, 10, "both"),
    (20, 90000, "both"),
    (40, 90000, "both"),
    (80, 90000, "both"),
    (40, 90000, "short"),
)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run_case(argv, env, timeout):
    # The reproducer forks a PTY child, which may have its own session.
    # A timeout cannot guarantee that child was reaped; stop the matrix.
    process = subprocess.Popen(
        argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, errors="replace", start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            # A detached PTY child may still hold pipe descriptors.
            process.stdout.close()
            process.stderr.close()
            process.wait(timeout=3)
        raise
    return process.returncode, stdout, stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repro", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Python 3.11+ required")
    if platform.system() != "Darwin" or not shutil.which("heap"):
        parser.error("macOS with the system heap tool is required")
    if args.repeats < 1 or args.timeout < 1:
        parser.error("repeats and timeout must be positive")
    repro = args.repro.resolve(strict=True)
    binary = args.binary.resolve(strict=True)
    if not repro.is_file() or not binary.is_file() or not os.access(binary, os.X_OK):
        parser.error("expected a readable reproducer and executable binary")
    file_info = subprocess.check_output(["/usr/bin/file", "-b", str(binary)], text=True)
    if "Mach-O" not in file_info:
        parser.error("use the native Mach-O Codex executable, not an npm wrapper")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    # The original reproducer discovers the binary as 'codex' on PATH.
    bin_dir = output / "bin"
    bin_dir.mkdir()
    (bin_dir / "codex").symlink_to(binary)
    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    version = subprocess.check_output([str(binary), "--version"], text=True).strip()
    metadata = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version,
        "binary": str(binary),
        "binary_sha256": sha256(binary),
        "binary_version": version,
        "repro_sha256": sha256(repro),
        "cases": CASES,
        "repeats": args.repeats,
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    results = []
    for repeat in range(args.repeats):
        # Rotate case order to reduce systematic warmup/order effects.
        offset = repeat % len(CASES)
        for n, size, mode in CASES[offset:] + CASES[:offset]:
            label = f"r{repeat + 1:02d}-n{n}-s{size}-{mode}"
            start = time.monotonic()
            try:
                code, stdout, stderr = run_case(
                    [sys.executable, str(repro), str(n), str(size), mode],
                    env, args.timeout,
                )
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                (output / f"{label}.aborted.txt").write_text(
                    "Aborted. Check for any surviving synthetic PTY child before retrying.\n"
                )
                raise SystemExit("Matrix aborted; check for surviving synthetic PTY child.")
            (output / f"{label}.stdout.txt").write_text(stdout)
            (output / f"{label}.stderr.txt").write_text(stderr)
            loaded = any(line.strip() == f"{n} {size} {mode} loaded: True"
                         for line in stdout.splitlines())
            samples = sum("nodes (" in line for line in stdout.splitlines())
            result = {
                "case": label, "returncode": code, "loaded": loaded,
                "heap_sample_lines": samples, "elapsed_seconds": time.monotonic() - start,
                "eligible_for_review": code == 0 and loaded and samples >= 2,
            }
            results.append(result)
            (output / "results.json").write_text(json.dumps(results, indent=2) + "\n")
            print(json.dumps(result), flush=True)
    return 0 if all(row["eligible_for_review"] for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())
