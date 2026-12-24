"""Offline, declaration-level Lean checks for reviewed, trusted scratch files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9']*(?:\.[A-Za-z_][A-Za-z_0-9']*)*")


def checkout(explicit):
    root = explicit or os.environ.get("FORMAL_ECON_DIR")
    if not root and os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                root = winreg.QueryValueEx(key, "FORMAL_ECON_DIR")[0]
        except FileNotFoundError:
            pass
    if not root or not Path(root).is_absolute():
        raise ValueError("Set FORMAL_ECON_DIR or pass --root with an absolute local path")
    root = Path(root).resolve(strict=True)
    for rel in ("lakefile.toml", "ledger/STATUS.md", "book/lean/Rubinstein.lean",
                "papers/lean/Papers.lean", "exams/lean/Exams.lean"):
        if not (root / rel).is_file():
            raise ValueError("Missing FormalEconomics file: " + rel)
    return root


def environment(root, library):
    pin = (root / "lean-toolchain").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"leanprover/lean4:v\d+\.\d+\.\d+(?:-rc\d+)?", pin):
        raise ValueError("Unsupported toolchain pin")
    elan = Path(os.environ["ELAN_HOME"]) if os.environ.get("ELAN_HOME") else Path.home() / ".elan"
    tool = elan / "toolchains" / pin.replace("/", "--").replace(":", "---") / "bin"
    lean = tool / ("lean.exe" if os.name == "nt" else "lean")
    if not lean.is_absolute() or not lean.is_file():
        raise ValueError("Missing installed elan toolchain " + pin)
    version = subprocess.run([lean, "--version"], capture_output=True, text=True,
                             encoding="utf-8", timeout=20, check=True).stdout.strip()
    if not version.startswith("Lean (version " + pin.split(":v")[1] + ","):
        raise ValueError("Lean version differs from pin")
    packages = root / ".lake/packages"
    mathlib = packages / "mathlib"
    if (mathlib / "lean-toolchain").read_text(encoding="utf-8").strip() != pin:
        raise ValueError("Mathlib pin differs from checkout")
    if not (mathlib / ".lake/build/lib/lean/Mathlib/Order/Basic.olean").is_file():
        raise ValueError("Missing Mathlib cache")
    paths = [root / ".lake/build/lib/lean", *sorted(packages.glob("*/.lake/build/lib/lean"))]
    if library:
        if not library.is_dir():
            raise ValueError("Missing local module directory")
        paths.insert(0, library.resolve())
    env = os.environ.copy()
    env["LEAN_PATH"] = os.pathsep.join(str(p) for p in paths if p.is_dir())
    return lean, env, version


def audit(output, name):
    prefix = re.escape("'" + name + "' ")
    results = re.findall("^" + prefix + r"(does not depend on any axioms|depends on axioms: \[[^\]]*\])$",
                         output, flags=re.MULTILINE)
    if len(results) != 1:
        raise ValueError("Missing or ambiguous axiom report for " + name)
    if results[0].startswith("does not"):
        return []
    axioms = {a.strip() for a in results[0].split("[", 1)[1][:-1].split(",")}
    if axioms - ALLOWED:
        raise ValueError("Unapproved dependency: " + ", ".join(sorted(axioms - ALLOWED)))
    return sorted(axioms)


def probe(name):
    if not NAME.fullmatch(name):
        raise ValueError("Use a fully qualified ASCII declaration name")
    return f"""
run_cmd do
  let info ← Lean.getConstInfo `{name}
  unless info matches .thmInfo _ do
    throwError "expected theorem"
#check {name}
#print axioms {name}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--library", type=Path, help="Trusted extra directory of built .olean modules")
    parser.add_argument("--source", type=Path, help="Reviewed local Lean scratch file")
    parser.add_argument("--decl", action="append", default=[], help="Theorem to check, repeatable")
    args = parser.parse_args()
    if bool(args.source) != bool(args.decl) or len(set(args.decl)) != len(args.decl):
        parser.error("Supply --source and one or more distinct --decl together")
    try:
        probes = "".join(probe(name) for name in args.decl)
        root = checkout(args.root)
        lean, env, version = environment(root, args.library)
        report = {"status": "environment_only", "root": str(root), "lean": version}
        if args.source:
            raw = args.source.read_bytes()
            report["source_sha256"] = hashlib.sha256(raw).hexdigest()
            # subprocess text mode translates LF on Windows. Normalize first
            # so an existing CRLF cannot turn into an invalid CR CR LF.
            source = raw.decode("utf-8-sig").replace("\r\n", "\n")
            process = subprocess.run([lean, "--stdin"], cwd=args.source.resolve().parent,
                                     input=source + "\n" + probes,
                                     capture_output=True, encoding="utf-8", env=env, timeout=240)
            if process.returncode:
                print((process.stdout + process.stderr)[-4000:], file=sys.stderr)
                raise ValueError("Lean compilation failed")
            report["axioms"] = {name: audit(process.stdout, name) for name in args.decl}
            report["status"] = "declarations_checked"
            report["diagnostics"] = (process.stdout + process.stderr).strip()
        print(json.dumps(report, ensure_ascii=False))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "incomplete", "reason": str(exc)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
