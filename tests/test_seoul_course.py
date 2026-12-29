from http.client import IncompleteRead
import json
from urllib.error import URLError
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from civic import seoul_course as course

PAGE = f"""
<input id="rsv_svc_id" value="{course.ID}">
<h3>{course.TITLE}</h3>
<ul>
<li>이용 대상 성인(특강에 관심 있는 성인 누구나)</li>
<li>장소 서울역사박물관</li>
<li>이용기간 2027.01.09 2027.01.09</li>
<li>접수기간 2026.12.21 10:00 <span>2027.01.04 17:00</span></li>
<li>이용요금 무료</li>
</ul>
<div class="select-reserv-view__actions"><button disabled>예약마감</button>
<input type="hidden" id="booking_end" value="Y">
<button>공지사항</button><button>문자알림</button><button>목록</button></div>
<script>예약마감</script><button disabled>예약마감</button>
"""


class SeoulTest(unittest.IsolatedAsyncioTestCase):
    async def test_bounded_result(self):
        with patch.object(course, "fetch", return_value=PAGE + "<p>untrusted</p>"):
            result = await course.check()
        self.assertEqual(result["reported_status"], "예약마감")
        self.assertIsNone(result["record_updated_at"])
        self.assertTrue(result["requires_human_review"])
        self.assertEqual(result["fee_won"], 0)
        self.assertEqual(result["official_original_url"], course.URL)
        self.assertNotIn("untrusted", str(result))

    async def test_public_evidence_and_limits(self):
        with patch.object(course, "fetch", return_value=PAGE) as fetch:
            reply = await course.call_tool(None, SimpleNamespace(name=course.TOOL, arguments={}))
        fetch.assert_called_once_with()
        self.assertFalse(reply.is_error)
        data = reply.structured_content
        self.assertEqual(json.loads(reply.content[0].text), data)
        self.assertEqual(data["service_id"], "S261217141334982364")
        self.assertTrue(data["official_original_url"].endswith("?rsv_svc_id=" + data["service_id"]))
        self.assertEqual(data["source_url"], "https://data.seoul.go.kr/dataList/OA-2268/S/1/datasetView.do")
        self.assertIn("서울특별시 공공데이터", data["attribution"])
        self.assertEqual(data["terms_url"], "https://data.seoul.go.kr/etc/accessTerms.do")
        self.assertEqual(data["dataset_updated_on_at_review"], "2026-12-29")
        self.assertIsNone(data["record_updated_at"])
        self.assertIsNone(data["additional_costs_won"])
        self.assertIsNone(data["notice_reuse_permission"])
        self.assertEqual(data["reported_status"], "예약마감")
        self.assertEqual(data["course_day"], "2027.01.09")
        self.assertEqual(data["registration_end"], "2027.01.04 17:00")

    async def test_missing_or_conflicting_notice_never_reuses_evidence(self):
        flag = '<input type="hidden" id="booking_end" value="Y">'
        for old, new in ((flag, ""), (flag, flag + flag), (flag, flag.replace('"Y"', '"N"')),
                         ("<button>목록", "<button>예약하기"), ("<li>이용요금 무료</li>", ""),
                         (course.ID, ""), ("접수기간", "교육기간"), ("</div>", ""),
                         ("</div>", '</div><div class="select-reserv-view__actions"></div>')):
            with (self.subTest(old=old, new=new),
                  patch.object(course, "fetch", return_value=PAGE.replace(old, new))):
                reply = await course.call_tool(None, SimpleNamespace(name=course.TOOL, arguments={}))
                self.assertTrue(reply.is_error)
                self.assertEqual(reply.structured_content, {"status": "review_required"})
                self.assertEqual(json.loads(reply.content[0].text), reply.structured_content)

    async def test_changed_or_ambiguous(self):
        for token in (course.ID, course.TITLE, "무료", "성인", "2027.01.04",
                      "2027.01.09", "disabled", "예약마감", "select-reserv-view__actions"):
            self.assertFalse(course.matches(PAGE.replace(token, "changed", 1)), token)
        with patch.object(course, "fetch", return_value=PAGE + "<li>이용요금 유료</li>"):
            self.assertEqual(await course.check(), {"status": "review_required"})

    async def test_no_arbitrary_inputs(self):
        with patch.object(course, "fetch") as fetch:
            for name, args in (("apply", {}), (course.TOOL, {"url": course.URL})):
                reply = await course.call_tool(None, SimpleNamespace(name=name, arguments=args))
                self.assertTrue(reply.is_error)
            fetch.assert_not_called()

    async def test_interrupted_read_and_wrapped_timeout(self):
        for error, status in ((IncompleteRead(b"partial"), "source_error"),
                              (URLError(TimeoutError()), "timeout")):
            with patch.object(course, "fetch", side_effect=error):
                reply = await course.call_tool(None, SimpleNamespace(name=course.TOOL, arguments={}))
                self.assertTrue(reply.is_error)
                self.assertEqual(reply.structured_content, {"status": status})

    async def test_failures(self):
        for error, reason in ((TimeoutError, "timeout"), (OSError, "source_error")):
            with patch.object(course, "fetch", side_effect=error):
                self.assertEqual(await course.check(), {"status": reason})
        self.assertIsNone(course.NoRedirect().redirect_request(None, None, 302, "", {}, course.URL))
