"""Every file that would be committed must use repo-relative paths only (no local absolute paths, no user name)."""
import getpass
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = {".zip", ".pdf", ".png", ".jpg", ".jpeg", ".gguf", ".rl", ".pyd", ".pyc", ".mp4"}

# drive-letter paths (C:\ or C:/) not preceded by a letter, so "https://" does not match
DRIVE = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]")
HOME_DIRS = re.compile(r"(?:/home/|/Users/|\\Users\\)[^\s/\\]+")


def committable_files():
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    # this file holds the patterns themselves, so it is skipped
    return [ROOT / p for p in out.splitlines()
            if Path(p).suffix.lower() not in BINARY and ROOT / p != Path(__file__).resolve()]


def test_no_absolute_paths_or_user_name():
    user = getpass.getuser().lower()
    home = str(Path.home()).lower()
    problems = []
    for f in committable_files():
        text = f.read_text(encoding="utf-8", errors="ignore")
        low = text.lower()
        rel = f.relative_to(ROOT).as_posix()
        for m in DRIVE.finditer(text):
            problems.append(f"{rel}: drive path near '{text[m.start():m.start() + 30]!r}'")
        for m in HOME_DIRS.finditer(text):
            problems.append(f"{rel}: home path '{m.group(0)}'")
        if home in low or home.replace("\\", "/") in low:
            problems.append(f"{rel}: contains the home folder path")
        if user and re.search(rf"\b{re.escape(user)}\b", low):
            problems.append(f"{rel}: contains the local user name")
    assert not problems, "\n".join(problems)


def test_private_folders_are_ignored():
    files = {p.relative_to(ROOT).as_posix() for p in committable_files()}
    leaked = [p for p in files if p.startswith(("ip/", "storage/", ".venv/"))]
    assert not leaked, leaked
