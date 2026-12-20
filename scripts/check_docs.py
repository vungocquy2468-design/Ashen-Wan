"""Check repository Markdown against Git and the Makefile, without running examples."""

from __future__ import annotations

import posixpath
import re
import shlex
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.+)")
ANCHOR = re.compile(r"""<a\s+(?:id|name)=["']([^"']+)["']""", re.I)
LINK = re.compile(
    r"""\]\(\s*(?:<([^>]+)>|((?:[^\s()]+|\([^()\n]*\))+))"""
    r"""|^\s*\[[^\]]+\]:\s*<?([^\s>]+)"""
    r"""|<(?:a|img)\s+[^>]*?(?:href|src)=["']([^"']+)["']""", re.I
)
# Only interpret examples, not package lists such as "apt install git make curl".
COMMAND = re.compile(r"(?:^|[`;&|$>])\s*make\s+([^`;&|#\n]+)")
RULE = re.compile(r"^([a-zA-Z0-9_.-]+(?: +[a-zA-Z0-9_.-]+)*)\s*:(?!=)", re.M)


def git_paths(root: Path, *args: str, stdin: bytes | None = None) -> set[str]:
    result = subprocess.run(["git", *args], cwd=root, input=stdin, stdout=subprocess.PIPE)
    if result.returncode and not (args[0] == "check-ignore" and result.returncode == 1):
        result.check_returncode()
    return set(result.stdout.decode("utf-8").split("\0")) - {""}


def slug(title: str) -> str:
    title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", title)
    title = re.sub(r"<[^>]+>", "", title)
    return re.sub(r"[^\w -]", "", title.strip().lower()).replace(" ", "-")


def commands(line: str) -> Iterator[str]:
    for match in COMMAND.finditer(line):
        try:
            tokens = shlex.split(match[1])
        except ValueError:
            tokens = match[1].split()
        for token in tokens:
            if token.startswith("-") or "=" in token:
                continue
            if not re.fullmatch(r"[a-zA-Z0-9_.-]+", token):
                break
            yield token


def scan(text: str) -> tuple[set[str], list[tuple[int, str]], list[tuple[int, str]]]:
    anchors, links, calls = set(), [], []
    fence = ""
    for line_no, line in enumerate(text.splitlines(), 1):
        if mark := FENCE.match(line):
            if not fence:
                fence = mark[1]
            elif mark[1].startswith(fence):
                fence = ""
            continue
        calls.extend((line_no, target) for target in commands(line))
        if fence:
            continue
        if title := HEADING.match(line):
            base = name = slug(title[1])
            index = 0
            while name in anchors:
                index += 1
                name = f"{base}-{index}"
            anchors.add(name)
        line = re.sub(r"(`+).*?\1", "code", line)
        anchors.update(ANCHOR.findall(line))
        for match in LINK.finditer(line):
            url = next(value for value in match.groups() if value)
            if not re.match(r"(?i)^(?:https?://|mailto:|tel:|//)", url):
                links.append((line_no, url))
    return anchors, links, calls


def destination(page: str, url: str) -> tuple[str, str]:
    path, _, anchor = url.partition("#")
    path = unquote(path.split("?")[0]).replace("\\", "/")
    if not path:
        return page, unquote(anchor)
    if path.startswith("/") or re.match(r"(?i)^(?:file:|[a-z]:)", path):
        return path, unquote(anchor)
    return posixpath.normpath(posixpath.join(posixpath.dirname(page), path)), unquote(anchor)


def check(root: Path) -> list[str]:
    tracked = git_paths(root, "ls-files", "--cached", "-z")
    files = {p for p in tracked if (root / p).is_file() and not (root / p).is_symlink()}
    dirs = {str(d) for p in files for d in PurePosixPath(p).parents}
    pages = {
        p: scan((root / p).read_text(encoding="utf-8-sig"))
        for p in sorted(files) if p.lower().endswith(".md")
    }
    makefile = (root / "Makefile").read_text(encoding="utf-8").replace("\\\n", " ")
    targets = {name for rule in RULE.findall(makefile) for name in rule.split()}
    errors, paths = [], set()
    references = []
    call_count = 0
    for page, (_, links, calls) in pages.items():
        for line, name in calls:
            call_count += 1
            if name not in targets:
                errors.append(f"{page}:{line}: unknown Make target '{name}'")
        for line, url in links:
            path, anchor = destination(page, url)
            if path == ".." or path.startswith(("../", "/")) or ":" in path or "\0" in path:
                errors.append(f"{page}:{line}: path outside repository")
                continue
            paths.add(path)
            references.append((page, line, path, anchor))
    # Check ignore rules even if a private target happens to exist locally.
    ignored = git_paths(root, "check-ignore", "--no-index", "-z", "--stdin",
                        stdin=b"".join(p.encode() + b"\0" for p in sorted(paths))) if paths else set()
    for page, line, path, anchor in references:
        where = f"{page}:{line}"
        if path in ignored:
            errors.append(f"{where}: ignored/private path '{path}'")
        elif path not in files and path not in dirs:
            errors.append(f"{where}: missing or untracked path '{path}'")
        elif anchor and path in pages and anchor not in pages[path][0]:
            errors.append(f"{where}: missing anchor '{path}#{anchor}'")
    print(f"{len(pages)} Markdown files, {len(references)} local links, {call_count} Make examples")
    return sorted(errors)


if __name__ == "__main__":
    problems = check(ROOT)
    for problem in problems:
        print(problem, file=sys.stderr)
    sys.exit(1 if problems else 0)
