import hashlib
import json
import os
import platform
import re
import subprocess
import time
from pathlib import Path
from contextlib import contextmanager
from setup import BENCH, FIXTURES, CACHE, HC, TS, BUN, RS, prepare, sha

def metadata():
    return dict(macos=platform.mac_ver()[0], chip=subprocess.check_output(
        ["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip(),
        sha256={p.name: sha(p) for p in [HC, TS, BUN, RS, FIXTURES / "projects.json", BENCH / "package-lock.json"]})


def parse_rss(stderr):
    # macOS time -l appends its report after the checker's own stderr.
    start_report = re.search(rb"^ *[0-9.]+ real +[0-9.]+ user +[0-9.]+ sys", stderr, re.M)
    rss = re.search(rb"^ *(\d+) +maximum resident set size", stderr, re.M)
    if not start_report or not rss or not int(rss[1]):
        raise RuntimeError(("Missing peak RSS", stderr[-500:]))
    return int(rss[1]), stderr[:start_report.start()]


def run(cwd, command, *, peak_rss=False):
    argv = ["/usr/bin/time", "-l", *command] if peak_rss else command
    start = time.perf_counter()
    p = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=150)
    ms = round(1000 * (time.perf_counter() - start), 3)
    stderr = p.stderr
    if peak_rss:
        rss, stderr = parse_rss(stderr)
    if p.returncode not in (0, 1, 2) or (stderr and command[0] != BUN) or bool(p.returncode) != bool(p.stdout):
        raise RuntimeError((cwd.name, command, p.returncode, p.stderr[:500], p.stdout[:300]))
    return (rss if peak_rss else ms), p.stdout



def daemon_sample(cwd, commands):
    # Run time around the server so RSS covers the project held in memory.
    args = commands["hc5"]
    status = subprocess.run([*args, "--daemon-status"], cwd=cwd, capture_output=True, timeout=15)
    match = re.fullmatch(rb"daemon: not running \((.+)\)\s*", status.stdout)
    if not match or status.returncode != 1:
        raise RuntimeError(("Expected stopped daemon", status.stdout))
    sock = Path(os.fsdecode(match[1]))
    cmd = ["/usr/bin/time", "-l", args[0], "--daemon-serve", "--sock", sock, *args[1:]]
    with subprocess.Popen(cmd, cwd=cwd, stderr=subprocess.PIPE) as server:
        try:
            deadline = time.monotonic() + 30
            while not sock.exists():
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Daemon failed to start")
                time.sleep(0.005)
            output = run(cwd, commands["fast"])[1]
        finally:
            subprocess.run([*args, "--daemon-stop"], cwd=cwd, check=True, timeout=15)
            _, stderr = server.communicate(timeout=30)
    if server.returncode:
        raise RuntimeError(("Daemon exited unexpectedly", stderr[:500]))
    rss, errors = parse_rss(stderr)
    if errors:
        raise RuntimeError(errors[:500])
    return rss, output


def diagnostics(out):
    return dict(count=len(re.findall(rb"error TS\d+:", out)),
                sha256=hashlib.sha256(out).hexdigest())


@contextmanager
def project(name):
    cwd, config = prepare(name)
    args = ["-p", config, "--noEmit"]
    plain = [*args, "--pretty", "false", "--incremental", "false"]
    commands = {"hc5": [HC, *args], "ts7": [TS, *plain],
                "bun": [BUN, "check", "--no-script", "--no-pretty", "--all", "-p", config],
                "tsrs": [RS, *plain], "tsrs-fast": [RS, *plain, "--fast"],
                "fast": [HC, *args, "--fast"]}
    def stop():
        subprocess.run([HC, *args, "--daemon-stop"], cwd=cwd, capture_output=True, timeout=15)
    stop()
    try:
        yield cwd, commands
    finally:
        stop()


@contextmanager
def changed(cwd, edits, atomic=False):
    originals = {}
    def write(p, content):
        if content is None:
            p.unlink(missing_ok=True)
        elif atomic:
            temp = p.with_name(p.name + ".hc5tmp")
            temp.write_bytes(content)
            os.replace(temp, p)
        else:
            p.write_bytes(content)
    try:
        for e in edits:
            p = cwd / e["file"]
            if cwd.resolve() not in p.resolve().parents:
                raise ValueError(p)
            originals.setdefault(p, p.read_bytes() if p.exists() else None)
            op = e.get("op", "replace")
            if op == "replace":
                text = p.read_text()
                if e["find"] not in text:
                    raise ValueError(e)
                write(p, text.replace(e["find"], e["replace"], e.get("count", 1)).encode())
            elif op == "write":
                write(p, e["content"].encode())
            elif op == "delete":
                write(p, None)
            else:
                raise ValueError(op)
        yield
    finally:
        for p, content in originals.items():
            write(p, content)


def save(name, report):
    (CACHE / (name + ".json")).write_text(json.dumps(report, indent=2) + "\n")
