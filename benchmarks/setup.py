import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent
FIXTURES = BENCH / "fixtures"
CACHE = ROOT / ".cache"
TOOLS = BENCH / "node_modules"
HC = ROOT / "bin/hc5"
TS = TOOLS / "@typescript/typescript-darwin-arm64/lib/tsc"
BUN = TOOLS / "@oven/bun-darwin-aarch64/bin/bun"
RS = TOOLS / "@tsrs/darwin-arm64/tsrs"
PROJECTS = json.loads((FIXTURES / "projects.json").read_text())
SPEED = ["react-vite", "webpack", "vscode", "supabase", "t3code"]
PARITY = sorted(p.stem for p in (FIXTURES / "mutations").glob("*.json"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def electron_types(path):
    dest = path / ".build/typings/electron.d.ts"
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", dest,
                    "https://github.com/electron/electron/releases/download/v43.7.7/electron.d.ts"], check=True)
    if sha(dest) + " *electron.d.ts" not in (path / "build/checksums/electron.txt").read_text():
        raise ValueError("Electron checksum mismatch")


def webpack_scope(path):
    # Reproduce the library fixture, excluding CLI, tooling and examples.
    config = path / "tsconfig.json"
    data = json.loads(config.read_text())
    data["include"] = [s for s in data["include"] if s.startswith(("declarations", "schemas/", "lib/"))]
    config.write_text(json.dumps(data, indent=2) + "\n")


def install(name, path):
    run = lambda *cmd: subprocess.run(cmd, cwd=path, check=True)
    if name == "react-vite":
        path = path / "apps/react-vite"
        shutil.copyfile(FIXTURES / "locks/react-vite.json", path / "package-lock.json")
        config = path / "tsconfig.json"
        data = json.loads(config.read_text())
        del data["compilerOptions"]["baseUrl"]
        config.write_text(json.dumps(data, indent=2) + "\n")
    if name == "vscode":
        electron_types(path)
    if name in ("react-vite", "vscode"):
        run("npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund")
    elif name == "webpack":
        run("node", TOOLS / "yarn/bin/yarn.js", "install", "--frozen-lockfile",
            "--ignore-scripts", "--registry", "https://registry.npmjs.org")
        webpack_scope(path)
    elif name in ("supabase", "t3code"):
        package = "pnpm" if name == "supabase" else "pnpm-t3"
        run("node", TOOLS / package / "bin/pnpm.cjs", "install",
            "--frozen-lockfile", "--ignore-scripts", "--reporter=append-only")
    else:
        shutil.copyfile(FIXTURES / "locks" / (name + ".lock"), path / "bun.lock")
        run(BUN, "install", "--ignore-scripts", "--frozen-lockfile")


def prepare(name):
    repo, rev, config = PROJECTS[name]
    target = CACHE / (name + "-" + rev)
    if not target.exists():
        print("Preparing", name, flush=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            archive = Path(tmp) / "source.tgz"
            subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", archive,
                            f"https://codeload.github.com/{repo}/tar.gz/{rev}"], check=True)
            source = Path(tmp) / "src"
            source.mkdir()
            subprocess.run(["tar", "-xzf", archive, "--strip-components=1", "-C", source], check=True)
            install(name, source)
            source.rename(target)
    return target / {"react-vite": "apps/react-vite", "vscode": "src"}.get(name, "."), config


def setup():
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        sys.exit("Requires Apple Silicon macOS")
    if sha(HC) != (ROOT / "bin/SHA256SUMS").read_text().split()[0]:
        sys.exit("hc5 checksum mismatch")
    CACHE.mkdir(exist_ok=True)
    if not all(p.exists() for p in (TS, RS, BUN)):
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund", "--ignore-scripts"], cwd=BENCH, check=True)
    for key in list(os.environ):
        if key.startswith("HC5_"):
            del os.environ[key]


if __name__ == "__main__":
    setup()
    for name in dict.fromkeys(sys.argv[1:] or SPEED + PARITY):
        prepare(name)
