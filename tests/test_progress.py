import unittest
from scripts.check_progress import ROOT, LOG, check, entries

ENTRY = """### 2026-12-20 · G2 · 조회
- 변경: 오류 처리
- 검증: 합성 0건 반환
- 미확인: 기기
- 다음: 장애 재현
"""


class Progress(unittest.TestCase):
    def test_actual_log(self):
        entries((ROOT / LOG).read_text(encoding="utf-8"))

    def test_docs_only(self):
        check(ENTRY, ENTRY, ["docs/connector-review.md", ".github/ISSUE_TEMPLATE/question.yml"])

    def test_change_requires_new_record(self):
        for path in ("civic/run.py", "experiments/iphone/Sources/Probe.swift",
                     ".github/workflows/preview.yml", "fixtures/busan.json", "tests/check.sh"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                check(ENTRY.replace("오류 처리", "설명 수정"), ENTRY, [path, LOG])
        with self.assertRaises(ValueError):
            check(ENTRY.replace("조회", "제목만 변경"), ENTRY, ["catalog.json", LOG])
        check(ENTRY.replace("조회", "새 조회") + ENTRY, ENTRY, ["catalog.json", LOG])

    def test_rejects_missing_or_duplicate_evidence_and_invalid_stage(self):
        for broken in ("", ENTRY + ENTRY, ENTRY.replace("G2", "G9"),
                       ENTRY.replace("검증:", "결과:"), ENTRY.replace("기기", " "),
                       ENTRY.replace("장애 재현", "TODO"), ENTRY.replace("12-20", "02-30")):
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                entries(broken)
