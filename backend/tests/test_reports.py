from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.api.schemas.workflow import WorkflowPlan, WorkflowTask
from app.core.config import get_settings
from app.main import app
from app.agents.report import QUESTIONS
from app.reporting.templates import find_report_template


LEAVE = "HG-HR-01_연차휴가신청서.html"
TRIP = "HG-EX-01_출장신청서.html"
PERSON = {"성명": "김나비", "소속": "개발팀", "사번": "A001", "직급": "G2"}
VALUES = {
    **PERSON, "사용단위": "연차", "시작일": "2026-12-14", "종료일": "2026-12-15", "사용일수": "2",
    "경조발생일": "2026-12-14", "휴가일수": "2", "적용시작일": "2026-12-14", "적용종료일": "2026-12-15",
    "출근시각": "08:00", "퇴근시각": "17:00", "근무내역1_근무일": "2026-12-15",
    "근무내역1_시작": "18:00", "근무내역1_종료": "20:00", "근무내역1_시간": "2",
    "휴직시작일": "2026-12-14", "휴직종료일": "2026-12-15", "출발일": "2026-12-14", "복귀일": "2026-12-15",
    "총청구액": "50000", "신청금액": "10000", "교육비총액": "20,000원", "출장지": "부산",
    "실제기간": "2026-12-14 ~ 2026-12-15", "주요성과": "계약 체결",
    "발생일시": "2026-12-14 10:00", "인지일시": "2026-12-14 10:30",
}


class ReportTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(patch.object(get_settings(), "reports_dir", Path(directory.name)))
        self.client = self.enterContext(TestClient(app))
        self.session = str(uuid4())
        self.planner = self.enterContext(patch("app.orchestration.graph._make_plan", side_effect=AssertionError))

    def chat(self, message, **params):
        response = self.client.post("/api/chat/messages", json={
            "session_id": self.session, "message": message, **params,
        })
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_catalog_and_all_interviews_to_pdf(self):
        response = self.client.get("/api/reports/templates")
        self.assertEqual(response.status_code, 200)
        items = response.json()["templates"]
        self.assertEqual(len({item["template_id"] for item in items}), 10)
        for item in items:
            with self.subTest(form=item["title"]):
                tid = item["template_id"]
                self.assertNotEqual(tid, "index.html")
                response = self.chat("작성", report_action="select", template_id=tid)
                asked = set()
                while response["status"] == "needs_input":
                    task = response["tasks"][-1]
                    result = task["result"]
                    field = result["next_field"]
                    self.assertNotIn(field, asked, response["content"])
                    asked.add(field)
                    self.assertNotIn(field, {"서명자", "작성일", "문서번호", "검토의견"})
                    answer = VALUES.get(field) or (result["choices"] or ["테스트"])[0]
                    response = self.chat(answer, reply_to=task["task_id"], template_id=tid, answers={field: answer})
                self.assertTrue(set(item["required_fields"]).issubset(asked))
                self.assertEqual(response["status"], "completed", response["content"])
                pdf = response["tasks"][-1]["result"]
                self.assertEqual(pdf["filename"], tid.replace(".html", ".pdf"))
                download = self.client.get(pdf["download_url"])
                self.assertEqual(download.status_code, 200)
                text = "".join(page.extract_text() for page in PdfReader(BytesIO(download.content)).pages)
                compact = "".join(text.split())
                for value in ("김나비", "개발팀", tid.split("_")[0]):
                    self.assertIn(value, compact)
                self.assertNotIn("{{", text)
                if tid == LEAVE:
                    self.assertNotIn("사유", asked)
                    self.assertIn("2026-12-15", compact)
                self.assertEqual(self.client.get(pdf["download_url"].replace(self.session, str(uuid4()))).status_code, 404)
        self.planner.assert_not_called()

    def test_conditional_prompts_and_escaping(self):
        for item in self.client.get("/api/reports/templates").json()["templates"]:
            template = find_report_template(item["template_id"])
            for choice in ("재택근무", "시차출퇴근제"):
                values = {"유형": choice, "사용단위": "반차", "신청시점": "사후 신청", "출장구분": "해외출장"}
                required = template.required({k: v for k, v in values.items() if k in template.fields})
                self.assertTrue(set(required).issubset(template.fields))
                self.assertTrue(set(required).issubset(QUESTIONS))
        with patch("app.services.reports.render_html_template_pdf", return_value=b"%PDF-") as render:
            response = self.client.post("/api/reports/generate", json={
                "session_id": self.session, "template_id": LEAVE,
                "values": {**VALUES, "성명": "<김&나비>", "사유": "개인일정\n둘째 날"},
            })
            self.assertEqual(response.json()["status"], "ready")
            html = render.call_args.args[0]
            self.assertEqual(html.count("&lt;김&amp;나비&gt;"), 2)
            self.assertIn("개인일정<br>둘째 날", html)

    def test_switch_cancel_and_invalid_answers(self):
        first = self.chat("작성", report_action="select", template_id=LEAVE)
        task = first["tasks"][0]["task_id"]
        self.assertIn("성함", first["content"])
        self.assertIn("부서", self.chat("김나비", reply_to=task)["content"])
        second = self.chat("변경", report_action="select", template_id=TRIP, reply_to=task)
        self.assertIn("성함", second["content"])
        self.assertNotIn("김나비", str(second))
        self.chat("취소", report_action="cancel", reply_to=task)
        self.assertFalse(self.chat("늦은 답", reply_to=task)["tasks"])
        self.planner.assert_not_called()
        self.assertEqual(self.client.post("/api/reports/templates").status_code, 405)
        for name in ("../" + LEAVE, "index.html", "unknown.html"):
            response = self.client.post("/api/reports/generate", json={
                "session_id": self.session, "template_id": name, "values": PERSON,
            })
            self.assertEqual(response.json()["status"], "not_ready")
        self.assertEqual(self.client.post("/api/chat/messages", json={"message": "  "}).status_code, 422)

    def test_date_validation_and_conditional_question(self):
        values = {**PERSON, "사용단위": "반차", "시작일": "2026-02-30", "종료일": "2026-02-10", "사용일수": "0.5"}
        for field, corrected in [("시작일", "2026-02-11"), ("종료일", "2026-02-11"), ("시작시각", "09:00")]:
            result = self.client.post("/api/reports/generate", json={
                "session_id": self.session, "template_id": LEAVE, "values": values,
            }).json()
            self.assertEqual(result["next_field"], field)
            self.assertIsNone(result["artifact_id"])
            values[field] = corrected

    def test_select_after_combined_request_preserves_plan_and_values(self):
        self.planner.side_effect = None
        self.planner.return_value = WorkflowPlan(tasks=[
            WorkflowTask(kind="report_generate", arguments={"values": {"신청자": "김나비"}}),
            WorkflowTask(kind="gmail_draft", depends_on=[0]),
        ])
        first = self.chat("김나비 이름으로 신청서 작성 후 메일 초안 작성")
        self.assertIn("양식 선택", first["content"])
        selected = self.chat("연차", report_action="select", template_id=LEAVE, reply_to=first["tasks"][0]["task_id"])
        self.assertIn("부서", selected["content"])
        self.assertEqual(selected["plan"][1]["kind"], "gmail_draft")
        self.assertEqual(self.planner.call_count, 1)
