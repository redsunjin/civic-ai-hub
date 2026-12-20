"""Compare two local data.go.kr metadata CSV snapshots. No network or registration."""
import argparse
import csv
import io
import json
from pathlib import Path

REQUIRED = {"목록키", "목록명", "제공기관명", "목록유형"}


def read_catalog(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp949")
    rows = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    headers = [key.strip() for key in (rows.fieldnames or [])]
    if not REQUIRED.issubset(headers) or len(set(headers)) != len(headers) or "" in headers:
        raise ValueError("목록 헤더 누락 또는 중복")
    rows.fieldnames = headers
    records = {}
    for row in rows:
        if None in row or None in row.values():
            raise ValueError(f"{rows.line_num}행 열 수 불일치")
        row = {k: v.strip() for k, v in row.items()}
        key = row["목록키"]
        if not all(row[k] for k in REQUIRED) or key in records:
            raise ValueError(f"{rows.line_num}행 필수값 누락 또는 중복 목록키")
        records[key] = row
    if not records:
        raise ValueError("빈 목록은 비교할 수 없습니다")
    return records


def compare(old, new, terms=()):
    if next(iter(old.values())).keys() != next(iter(new.values())).keys():
        raise ValueError("열 구성이 변경되었습니다. 공식 명세를 먼저 확인하세요")
    for key in sorted(old.keys() | new.keys()):
        before, after = old.get(key), new.get(key)
        if before == after:
            continue
        row = after or before
        if terms and not any(term in record.get(k, "") for term in terms
                             for record in (before, after) if record
                             for k in ("목록명", "키워드", "제공기관명")):
            continue
        changed = sorted(k for k in row if before and after and before[k] != after[k])
        yield {"상태": "신규" if not before else "누락" if not after else "변경",
               **{k: row[k] for k in sorted(REQUIRED)}, "변경항목": changed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--term", action="append", default=[])
    args = parser.parse_args()
    try:
        for item in compare(read_catalog(args.before.read_bytes()),
                            read_catalog(args.after.read_bytes()), args.term):
            print(json.dumps(item, ensure_ascii=False))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
