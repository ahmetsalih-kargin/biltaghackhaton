"""Read-only R14 audit. Only aggregate counts leave the scanner."""
import json
import re
import subprocess
from pathlib import Path

from dotenv import dotenv_values

GOOGLE = re.compile(rb"AIza[A-Za-z0-9_-]{35}")


def matches(data, keys):
    return bool(GOOGLE.search(data)), any(key in data for key in keys if key)


def env_path(path):
    return path.rsplit(b"/", 1)[-1].lower() == b".env"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def paths(*args):
    return [p for p in git(*args).split(b"\0") if p]


def scan():
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise RuntimeError("Full history required")
    env = dotenv_values(".env", interpolate=False)
    keys = {env[k].encode() for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY") if env.get(k)}
    commits = git("rev-list", "--all", "--reflog").splitlines()
    index = paths("ls-files", "-z")
    files = index + paths("ls-files", "--others", "--exclude-standard", "-z")
    rules = git("check-ignore", "-v", "--no-index", ".env")
    result = dict(commits=len(commits), ignore=rules.startswith(b".gitignore:"),
                  local_key_available=bool(keys), tracked_env=sum(map(env_path, index)),
                  historical_env=0, index=len(index), files=0, objects=0,
                  pattern_hits=0, local_key_hits=0)

    def check(data):
        pattern, literal = matches(data, keys)
        result["pattern_hits"] += int(pattern)
        result["local_key_hits"] += int(literal)

    for commit in commits:
        names = paths("ls-tree", "-rz", "--name-only", commit.decode("ascii"))
        result["historical_env"] += int(any(map(env_path, names)))
    check(git("log", "--all", "--reflog", "--full-history", "--root", "-m", "-p",
              "--no-ext-diff", "--no-textconv", "--text", "--no-color"))
    # Includes binary blobs, commit messages, tags and unreachable local objects.
    data = git("cat-file", "--batch-all-objects", "--batch")
    pos = 0
    while pos < len(data):
        end = data.index(b"\n", pos)
        size = int(data[pos:end].split()[-1])
        check(data[end+1:end+1+size])
        result["objects"] += 1
        pos = end + size + 2
    for name in files:
        path = Path(name.decode("utf-8"))
        if path.is_file() and not path.is_symlink():
            check(path.read_bytes())
            result["files"] += 1
    return result


if __name__ == "__main__":
    report = scan()
    print(json.dumps(report))
    if not report["ignore"] or any(report[k] for k in
            ("tracked_env", "historical_env", "pattern_hits", "local_key_hits")):
        raise SystemExit(1)
