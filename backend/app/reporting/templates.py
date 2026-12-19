from dataclasses import dataclass
from pathlib import Path
import re

from app.core.config import PROJECT_ROOT


TEMPLATE_DIR = PROJECT_ROOT / "docs" / "한결테크_서식템플릿_10종"
PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")
# The originals have no required markers. Keep the interview policy separate
# from the printable fields, in the order in which questions should be asked.
COMMON = ("성명", "소속", "사번", "직급")
FORM_FIELDS = {
    "HG-HR-01_연차휴가신청서": ("사용단위", "시작일", "종료일", "사용일수"),
    "HG-HR-02_경조휴가신청서": ("구분", "대상", "경조발생일", "시작일", "종료일", "휴가일수"),
    "HG-HR-03_유연재택근무신청서": ("유형", "적용시작일", "적용종료일", "사유"),
    "HG-HR-04_시간외근무신청서": (
        "신청시점", "보상방식", "근무내역1_근무일", "근무내역1_구분", "근무내역1_시작",
        "근무내역1_종료", "근무내역1_시간", "수행업무",
    ),
    "HG-HR-05_휴직신청서": ("휴직종류", "휴직시작일", "휴직종료일", "연장여부", "휴직사유"),
    "HG-EX-01_출장신청서": ("출장구분", "출장지", "출발일", "복귀일", "출장목적", "교통수단"),
    "HG-EX-02_출장비정산서": ("출장신청문서번호", "출장구분", "출장지", "실제기간", "주요성과", "총청구액"),
    "HG-BN-01_경조금신청서": ("구분", "대상", "대상자성명", "경조발생일", "신청금액"),
    "HG-BN-02_교육비지원신청서": ("지원유형", "교육명", "교육기관", "교육기간", "직무연관성", "교육비총액", "신청금액"),
    "HG-SC-01_보안사고신고서": (
        "연락처", "신분구분", "사고유형", "발생일시", "인지일시", "개인정보포함", "영향범위", "경위", "즉시조치",
    ),
}


@dataclass(frozen=True)
class ReportTemplate:
    path: Path
    title: str
    source: str
    fields: tuple[str, ...]
    hints: dict[str, str]

    def required(self, values: dict[str, str]) -> tuple[str, ...]:
        fields = COMMON + FORM_FIELDS[self.path.stem]
        if "반차" in values.get("사용단위", ""):
            fields += ("시작시각",)
        if values.get("유형") == "재택근무":
            fields += ("재택요일", "근무장소")
        if values.get("유형") == "시차출퇴근제":
            fields += ("출근시각", "퇴근시각")
        if "사후" in values.get("신청시점", ""):
            fields += ("긴급사유",)
        if "해외" in values.get("출장구분", "") and "해외지역등급" in self.fields:
            fields += ("해외지역등급",)
        return fields


def find_report_template(template_id: str | None) -> ReportTemplate | None:
    # Derive paths exclusively from known filenames, never from a client path.
    path = next((TEMPLATE_DIR / f"{stem}.html" for stem in FORM_FIELDS if f"{stem}.html" == template_id), None)
    if not path or path.is_symlink() or not path.is_file():
        return None
    source = path.read_text(encoding="utf-8-sig")
    source = source.replace(
        "(G1 / G2 / G3 / G4 / G5)",
        "(사원 / 대리 / 과장 / 차장 / 부장 / 팀장)",
    )
    heading = re.search(r"<h1>([^<]+)</h1>", source)
    fields = tuple(dict.fromkeys(name.strip() for name in PLACEHOLDER.findall(source)))
    hints = dict(re.findall(r'\{\{([^{}]+)\}\}</span>\s*<span class="hint">\(([^<]+)\)</span>', source))
    template = ReportTemplate(path, heading[1] if heading else path.stem, source, fields, hints)
    if not set(template.required({})).issubset(fields):
        raise ValueError("서식에 필수 입력란이 누락되었습니다. 원본 파일을 확인해 주세요.")
    return template
