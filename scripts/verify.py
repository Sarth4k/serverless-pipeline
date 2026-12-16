"""Local verification. No AWS session required."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

os.chdir(Path(__file__).resolve().parents[1])


def run(*args):
    subprocess.run(args, check=True)


run(sys.executable, "scripts/package.py")
run(sys.executable, "-m", "pytest", "-q")
scanner = Path("build/tfsec-windows-amd64.exe")
if scanner.exists():
    expected = "c177de9da7f75965fdd7b7785ad7d668dfec36b28e6f6b5d62c84a4dfa6374b5"
    if hashlib.sha256(scanner.read_bytes()).hexdigest() != expected:
        sys.exit("Unexpected tfsec binary")
    scanner = str(scanner.resolve())
else:
    scanner = shutil.which("tfsec")
if not scanner:
    sys.exit("Provide tfsec 1.28.14 on PATH or the verified Windows build in build/")
for root in ("bootstrap", "infra"):
    run("terraform", "fmt", "-check", root)
    if not Path(root, ".terraform/providers").exists():
        run("terraform", "-chdir="+root, "init", "-backend=false", "-lockfile=readonly")
    run("terraform", "-chdir="+root, "validate", "-no-color")
    run(scanner, root, "--no-module-downloads", "--no-color", "--concise-output")
run(sys.executable, "scripts/scan.py")