from http.client import IncompleteRead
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
<div class="select-reserv-view__actions"><button disabled>예약마감</button></div>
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
