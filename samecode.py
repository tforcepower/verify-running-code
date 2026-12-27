#!/usr/bin/env python3
"""samecode.py - is the code that runs the code that you tested?

    python3 samecode.py freeze app -o tested.json      after the tests: write down each file of the folder with its SHA-256
    python3 samecode.py verify app tested.json         before the start: is the folder still the same?
    python3 samecode.py git    app                     does the last commit hold the files that lie on the disk?

and inside your own program, at its start:

    import samecode
    samecode.check_loaded("tested.json", "app")        stops when Python has loaded another copy, or a changed file

"git status" does not see everything: a file marked with assume-unchanged or skip-worktree may differ from the commit for months
and is not shown. The git command here compares the bytes themselves.

Exit code: 0 the same, 1 not the same, 2 wrong use. Python 3.9 or newer, no other packages."""
import argparse
import hashlib
import json
import os
import subprocess
import sys

SKIP = {"__pycache__", ".git", ".DS_Store", ".venv", "venv", "node_modules"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(folder):
    """{path inside the folder: SHA-256}. A link is written down as the place that it points to."""
    found = {}
    for place, folders, names in os.walk(folder):
        folders[:] = sorted(f for f in folders if f not in SKIP)
        for name in sorted(names):
            if name in SKIP or name.endswith(".pyc"):
                continue
            path = os.path.join(place, name)
            key = os.path.relpath(path, folder).replace(os.sep, "/")
            if os.path.islink(path):
                found[key] = "link to " + os.readlink(path)
            else:
                with open(path, "rb") as handle:
                    found[key] = sha(handle.read())
    return found


def compare(tested, now):
    """[(what, path)]: changed, missing and new files."""
    return ([("CHANGED", p) for p in sorted(tested) if p in now and now[p] != tested[p]]
            + [("MISSING", p) for p in sorted(tested) if p not in now]
            + [("NEW", p) for p in sorted(now) if p not in tested])


def loaded(folder, modules=None):
    """{path inside the folder: file that Python has loaded} for every module that belongs to the program by its name."""
    names = {p[:-3].replace("/", "."): p for p in files(folder) if p.endswith(".py")}
    names.update({k[:-9]: p for k, p in list(names.items()) if k.endswith(".__init__")})
    return {names[n]: os.path.realpath(m.__file__) for n, m in list((sys.modules if modules is None else modules).items())
            if n in names and getattr(m, "__file__", None)}


def check_loaded(manifest, folder, modules=None):
    """Raises RuntimeError when a loaded module is not the tested file."""
    with open(manifest, encoding="utf-8") as handle:
        tested = json.load(handle)
    wrong = []
    for key, path in loaded(folder, modules).items():
        with open(path, "rb") as handle:
            now = sha(handle.read())
        if path != os.path.realpath(os.path.join(folder, key)):
            wrong.append(f"{key} was loaded from another place: {path}")
        elif now != tested.get(key):
            wrong.append(f"{key} is not the tested file")
    if wrong:
        raise RuntimeError("this is not the code that was tested: " + "; ".join(wrong))


def against_git(folder):
    """[(what, path)]: files whose bytes differ from the last commit, with the marks that hide them from git status."""
    git = lambda *w: subprocess.run(["git", "-C", folder, *w], capture_output=True, check=True).stdout
    found = []
    for row in git("ls-files", "-v", "-z", "--", ".").decode().split("\0"):
        if not row:
            continue
        mark, name = row[0], row[2:]
        hidden = " (hidden from git status)" if mark.islower() or mark == "S" else ""
        path = os.path.join(folder, name)
        try:
            committed = git("show", f"HEAD:./{name}")
        except subprocess.CalledProcessError:
            found.append(("NOT COMMITTED", name))
            continue
        if not os.path.lexists(path):
            found.append(("MISSING" + hidden, name))
        elif not os.path.islink(path):
            with open(path, "rb") as handle:
                if handle.read().replace(b"\r\n", b"\n") != committed.replace(b"\r\n", b"\n"):
                    found.append(("CHANGED" + hidden, name))
    return found + [("NOT IN GIT", n) for n in git("ls-files", "-o", "--exclude-standard", "-z", "--", ".").decode().split("\0") if n]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Is the code that runs the code that you tested?")
    sub = parser.add_subparsers(dest="what", required=True)
    p = {n: sub.add_parser(n) for n in ("freeze", "verify", "git")}
    for part in p.values():
        part.add_argument("folder")
    p["freeze"].add_argument("-o", "--out", required=True)
    p["verify"].add_argument("manifest")
    a = parser.parse_args(argv)
    if not os.path.isdir(a.folder):
        parser.error(f"no folder {a.folder}")
    if a.what == "freeze":
        found = files(a.folder)
        with open(a.out, "x", encoding="utf-8") as handle:  # "x": a manifest is never written over
            json.dump(found, handle, indent=1, sort_keys=True)
        print(f"{len(found)} files written down in {a.out}")
        return 0
    if a.what == "verify":
        with open(a.manifest, encoding="utf-8") as handle:
            found = compare(json.load(handle), files(a.folder))
    else:
        try:
            found = against_git(a.folder)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("no git repository with a commit here, or git is not installed")
            return 2
    for what, path in found:
        print(f"{what:32} {path}")
    print("the same" if not found else f"NOT THE SAME: {len(found)} file{'' if len(found) == 1 else 's'}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
