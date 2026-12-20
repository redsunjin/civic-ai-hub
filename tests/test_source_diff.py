import unittest

from scripts.source_diff import compare, read_catalog


def sample(body, encoding="utf-8-sig"):
    return read_catalog(("목록키,목록명,제공기관명,목록유형,주기\n" + body).encode(encoding))


class SourceDiff(unittest.TestCase):
    def test_changes_and_encodings(self):
        old = sample("01,강좌,합성시,FILE,연간\n2,시설,가상공사,API,일간\n4,동일,가상부,API,월간", "cp949")
        new = sample("01,교육,합성시,FILE,분기\n3,주택,가상공사,API,일간\n4,동일,가상부,API,월간")
        diff = list(compare(old, new))
        self.assertEqual([item["상태"] for item in diff], ["변경", "누락", "신규"])
        self.assertEqual(diff[0]["변경항목"], ["목록명", "주기"])
        self.assertEqual([r["목록키"] for r in compare(old, new, ["강좌"])], ["01"])

    def test_bad_snapshots(self):
        for value in ("", "1,가,나,API", "1,가,나,API,연간\n1,나,다,FILE,월간", ",가,나,API,연간"):
            with self.assertRaises(ValueError):
                sample(value)
        with self.assertRaises(ValueError):
            read_catalog(b"wrong,header\nA,B")

    def test_changed_schema(self):
        old = sample("1,가,나,API,연간")
        new = sample("1,가,나,API,월간")
        del new["1"]["주기"]
        with self.assertRaises(ValueError):
            list(compare(old, new))
