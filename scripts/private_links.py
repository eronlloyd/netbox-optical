"""Find private claude.ai links (sessions, projects, chats, artifacts) and session trailers.

    python scripts/private_links.py                     # every tracked file
    python scripts/private_links.py --commits main..HEAD  # commit messages in a range
    python scripts/private_links.py --text body.md      # any text, such as a PR body

Those links open only for their owner and leak IDs, so they never go into the repository,
commit messages, pull requests or issues (AGENTS.md). Exits 1 when it finds one."""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_RE = re.compile(
    r"claude\.ai/(?:code/)?(?:session_|project/|chat/|artifact/|share/)[A-Za-z0-9_-]+"
    r"|^Claude-Session:",
    re.M,
)


def findings(name: str, text: str) -> list[str]:
    """``name:line: match`` for each private link or trailer in ``text``."""
    return [
        f"{name}:{text.count(chr(10), 0, m.start()) + 1}: {m.group(0)}"
        for m in PRIVATE_RE.finditer(text)
    ]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--commits", help="check the messages of the commits in this range")
    parser.add_argument("--text", type=Path, help="check this file's text")
    args = parser.parse_args(argv)
    found = []
    if args.commits:
        for sha in git("rev-list", args.commits).split():
            found += findings(f"commit {sha[:9]}", git("log", "-1", "--format=%B", sha))
    elif args.text:
        found += findings(str(args.text), args.text.read_text(encoding="utf-8"))
    else:
        for name in git("ls-files", "-z").split("\0"):
            path = ROOT / name
            if name and path.is_file() and path.suffix.lower() not in {".png", ".pdf", ".jpg"}:
                try:
                    found += findings(name, path.read_text(encoding="utf-8"))
                except UnicodeDecodeError:
                    continue
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
