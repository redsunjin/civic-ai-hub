"""Check progress entries in the current checkout, optionally against a Git base."""
import argparse
from datetime import date
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LOG = "docs/progress.md"
FIELDS = ("변경", "검증", "미확인", "다음")


def entries(text):
    result = set()
    for section in re.split(r"^### ", text, flags=re.M)[1:]:
        title, _, body = section.partition("\n")
        match = re.fullmatch(r"(\d{4}-\d{2}-\d{2}) · G[0-5] · (\S.*)", title)
        if not match or title in result:
            raise ValueError(f"날짜 · G단계 · 고유 제목을 확인하세요: {title}")
        date.fromisoformat(match[1])
        for field in FIELDS:
            lines = re.findall(rf"^- {field}:[ \t]*(.*)$", body, re.M)
            if len(lines) != 1 or lines[0].strip().lower() in {"", "todo", "tbd", "-", "..."}:
                raise ValueError(f"{title} 항목에 {field} 내용을 한 번 작성하세요.")
        result.add(title)
    if not result:
        raise ValueError("진행 기록이 없습니다.")
    return result


def requires_entry(path):
    return not (path.endswith(".md") or path.startswith(".github/ISSUE_TEMPLATE/"))


def check(current, old, paths):
    titles = entries(current)
    if any(map(requires_entry, paths)):
        previous = entries(old) if old else set()
        if not titles - previous or len(titles) <= len(previous):
            raise ValueError(f"기능 변경에 대한 새 항목을 {LOG}에 추가하세요.")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    args = parser.parse_args()
    paths, old = [], ""
    if args.base:
        base = git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").strip()
        paths = git("diff", "--no-renames", "--name-only", "-z", base, "--").split("\0")[:-1]
        if git("ls-tree", "--name-only", base, "--", LOG).strip():
            old = git("show", base + ":" + LOG)
    check((ROOT / LOG).read_text(encoding="utf-8"), old, paths)
    print(f"진행 기록 형식 확인 · 비교 파일 {len(paths)}개")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from error
