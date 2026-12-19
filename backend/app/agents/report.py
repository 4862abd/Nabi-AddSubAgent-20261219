from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
import re

from app.reporting.templates import PLACEHOLDER, ReportTemplate


FIELD_PLACEHOLDER_ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "general": {
        "title": ("title", "제목", "보고서명"),
        "author": ("author", "작성자", "신청인", "신청자", "성명"),
        "department": ("department", "소속", "부서"),
        "report_date": ("report_date", "보고일", "작성일", "신청일"),
        "period_start": ("period_start", "보고기간시작일", "기간시작일", "시작일", "출발일"),
        "period_end": ("period_end", "보고기간종료일", "기간종료일", "종료일", "복귀일"),
        "content": (
            "content", "내용", "업무내용", "업무내역", "업무보고내용", "보고내용",
            "상세내용", "주요내용", "경조내용", "출장목적", "목적", "사유", "신청사유", "주요성과",
        ),
    },
    "annual_leave": {
        "title": ("title", "제목", "서식명"),
        "applicant": ("applicant", "신청자", "신청인", "성명"),
        "department": ("department", "소속", "부서"),
        "application_date": ("application_date", "신청일", "작성일"),
        "leave_start": ("leave_start", "휴가시작일", "시작일"),
        "leave_end": ("leave_end", "휴가종료일", "종료일"),
        "reason": ("reason", "사유"),
        "handover": ("handover", "인계내용"),
        "contact": ("contact", "비상연락처", "연락처"),
    },
}


def _normalize_placeholder(name: str) -> str:
    return re.sub(r"\s+", "", name).lower()


def template_fields(template: ReportTemplate) -> dict[str, str]:
    profile = "annual_leave" if template.path.stem.startswith("HG-HR-01") else "general"
    aliases = {
        _normalize_placeholder(alias): key
        for key, names in FIELD_PLACEHOLDER_ALIASES[profile].items()
        for alias in names
    }
    return {name: aliases.get(_normalize_placeholder(name), name) for name in template.fields}


def resolve_values(fields: dict[str, str], values: dict[str, str]) -> dict[str, str]:
    """Use exact template slots first, then a unique matching alias from chat."""
    aliases = {}
    for group in FIELD_PLACEHOLDER_ALIASES.values():
        for key, names in group.items():
            aliases.setdefault(key, set()).update(_normalize_placeholder(name) for name in names)
    entered = {_normalize_placeholder(k): v for k, v in values.items() if isinstance(v, str)}
    resolved = {}
    counts = Counter(fields.values())
    slots = {_normalize_placeholder(name) for name in fields}
    for name, key in fields.items():
        normalized = _normalize_placeholder(name)
        if normalized in entered:
            resolved[name] = entered[normalized]
        elif counts[key] == 1:
            matches = [entered[k] for k in aliases.get(key, ()) if k in entered and k not in slots]
            if len(matches) == 1:
                resolved[name] = matches[0]
    return resolved


DATE_PAIRS = {"종료일": "시작일", "복귀일": "출발일", "적용종료일": "적용시작일", "휴직종료일": "휴직시작일"}
DATES = {*DATE_PAIRS, *DATE_PAIRS.values(), "경조발생일", "근무내역1_근무일"}
TIMES = {"시작시각", "출근시각", "퇴근시각", "근무내역1_시작", "근무내역1_종료"}
RELATIVE_DAY_OFFSETS = {
    "오늘": 0, "금일": 0,
    "내일": 1,
    "모레": 2,
    "글피": 3,
    "어제": -1,
    "그제": -2, "그저께": -2,
}
KOREAN_HOURS = {
    "한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6,
    "일곱": 7, "여덟": 8, "아홉": 9, "열": 10, "열한": 11, "열두": 12,
}
KOREAN_DIGITS = {"영": 0, "공": 0, "일": 1, "이": 2, "삼": 3, "사": 4,
                 "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9}
QUESTIONS = {
    "성명": "작성하시는 분의 성함은 무엇인가요?",
    "소속": "어느 부서에 소속되어 있나요?",
    "사번": "사번을 알려 주세요.",
    "직급": "직급을 선택해 주세요.",
    "사용단위": "어떤 단위로 연차를 사용하시나요?",
    "시작시각": "휴가를 몇 시부터 사용하시나요?",
    "대상자성명": "경조사 대상자의 성함은 무엇인가요?",
    "경조발생일": "경조사 날짜는 언제인가요?",
    "휴가일수": "휴일을 제외한 휴가 일수는 며칠인가요?",
    "구분": "어떤 경조사인가요?",
    "대상": "경조사 대상은 누구인가요?",
    "시작일": "휴가는 언제부터인가요?",
    "종료일": "휴가 마지막 날은 언제인가요?",
    "사용일수": "이번에 연차를 며칠 사용하시나요? 반차는 0.5, 반반차는 0.25로 입력해 주세요.",
    "유형": "어떤 근무 방식을 신청하시나요?",
    "적용시작일": "변경한 근무 방식을 언제부터 적용할까요?",
    "적용종료일": "언제까지 적용할까요?",
    "사유": "근무 방식을 변경하려는 이유를 알려 주세요.",
    "재택요일": "어떤 요일에 재택근무를 하시나요?",
    "근무장소": "재택근무 장소를 알려 주세요.",
    "출근시각": "몇 시에 출근하시나요?",
    "퇴근시각": "몇 시에 퇴근하시나요?",
    "신청시점": "시간외근무를 언제 신청하시나요?",
    "보상방식": "어떤 보상 방식을 원하시나요?",
    "근무내역1_근무일": "시간외근무를 하는 날짜는 언제인가요?",
    "근무내역1_시작": "몇 시에 시간외근무를 시작하시나요?",
    "근무내역1_종료": "몇 시에 시간외근무를 마치시나요?",
    "수행업무": "시간외근무 중 수행할 업무를 알려 주세요.",
    "긴급사유": "사후 신청이 필요한 긴급 사유를 알려 주세요.",
    "휴직종류": "어떤 휴직을 신청하시나요?",
    "휴직시작일": "휴직은 언제부터인가요?",
    "휴직종료일": "휴직 마지막 날은 언제인가요?",
    "연장여부": "처음 신청하시나요, 기존 휴직을 연장하시나요?",
    "휴직사유": "휴직 사유를 알려 주세요.",
    "출장구분": "어떤 유형의 출장인가요?",
    "출발일": "언제 출발하시나요?",
    "복귀일": "언제 복귀하시나요?",
    "교통수단": "어떤 교통수단을 이용하시나요?",
    "해외지역등급": "출장지의 해외 지역 등급을 선택해 주세요.",
    "출장신청문서번호": "기존 출장 신청서의 문서번호를 알려 주세요.",
    "주요성과": "출장에서 얻은 주요 성과는 무엇인가요?",
    "총청구액": "이번에 청구할 출장비는 총 얼마인가요?",
    "출장지": "출장지는 어디인가요?",
    "출장목적": "출장 목적을 알려 주세요.",
    "실제기간": "실제 출장 기간을 알려 주세요. 예) 2026-12-14 ~ 2026-12-16",
    "근무내역1_구분": "근무 구분을 알려 주세요. 예) 연장, 야간, 휴일",
    "근무내역1_시간": "총 근무 시간은 몇 시간인가요?",
    "신청금액": "얼마를 신청하시나요?",
    "지원유형": "어떤 교육비 지원을 신청하시나요?",
    "교육명": "교육 과정이나 지원 대상의 이름은 무엇인가요?",
    "교육기관": "어디에서 교육을 받으시나요?",
    "교육기간": "교육 기간을 알려 주세요. 예) 2026-12-14 ~ 2026-12-16",
    "직무연관성": "이번 교육은 담당 업무와 어떤 관련이 있나요?",
    "교육비총액": "전체 교육비는 얼마인가요?",
    "연락처": "신고자에게 연락할 수 있는 전화번호를 알려 주세요.",
    "신분구분": "신고자의 근무 신분을 선택해 주세요.",
    "사고유형": "어떤 보안사고가 발생했나요?",
    "발생일시": "사고가 발생한 날짜와 시각은 언제인가요? 모르면 ‘미상’으로 답해 주세요.",
    "인지일시": "사고를 처음 알게 된 날짜와 시각은 언제인가요?",
    "개인정보포함": "사고와 관련된 정보에 개인정보가 포함되어 있나요?",
    "영향범위": "현재까지 확인한 피해나 영향 범위를 알려 주세요.",
    "즉시조치": "사고를 확인한 직후 어떤 조치를 하셨나요?",
    "경위": "사고 경위를 알려 주세요. 비밀번호나 인증키는 입력하지 마세요.",
}

JOB_GRADE_CHOICES = ("사원", "대리", "과장", "차장", "부장", "팀장")
JOB_GRADE_CODES = dict(zip(("G1", "G2", "G3", "G4", "G5"), JOB_GRADE_CHOICES))


def _korean_minute(value: str) -> int | None:
    if value in KOREAN_DIGITS:
        return KOREAN_DIGITS[value]
    if value == "십":
        return 10
    if value.startswith("십") and value[1:] in KOREAN_DIGITS:
        return 10 + KOREAN_DIGITS[value[1:]]
    tens, separator, ones = value.partition("십")
    if separator and tens in KOREAN_DIGITS and KOREAN_DIGITS[tens] in {1, 2, 3, 4, 5}:
        if not ones or ones in KOREAN_DIGITS:
            return KOREAN_DIGITS[tens] * 10 + (KOREAN_DIGITS[ones] if ones else 0)
    return None


def _normalize_korean_time(value: str) -> tuple[str | None, str | None]:
    normalized = re.sub(r"\s+", "", value)
    match = re.fullmatch(
        r"(?:(오전|오후))?(\d{1,2}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|열한|열두)시"
        r"(?:(반)|(\d{1,2}|[영공일이삼사오육칠팔구십]+)분)?",
        normalized,
    )
    if not match:
        return None, None

    period, raw_hour, half, raw_minute = match.groups()
    hour = int(raw_hour) if raw_hour.isdigit() else KOREAN_HOURS[raw_hour]
    if not 1 <= hour <= 12:
        return None, "시각은 1시부터 12시 사이로 입력해 주세요."
    minute = 30 if half else 0
    if raw_minute:
        minute = int(raw_minute) if raw_minute.isdigit() else _korean_minute(raw_minute)
        if minute is None or not 0 <= minute <= 59:
            return None, "분은 0분부터 59분 사이로 입력해 주세요."
    if period is None:
        display_time = raw_hour + "시"
        if half:
            display_time += " 반"
        elif raw_minute:
            display_time += " " + raw_minute + "분"
        return None, f"오전 {display_time} 또는 오후 {display_time} 중 하나를 선택해 주세요."

    hour %= 12
    if period == "오후":
        hour += 12
    return f"{hour:02d}:{minute:02d}", None


def validate_answer(name: str, values: dict[str, str], allow_natural_date_time: bool = False) -> str:
    value = values.get(name, "")
    if name in DATES:
        offset = None
        if allow_natural_date_time:
            normalized = re.sub(r"\s+", "", value)
            offset = RELATIVE_DAY_OFFSETS.get(normalized)
            if offset is None:
                relative_match = re.fullmatch(r"(\d+)일(후|뒤|전|앞)", normalized)
                if relative_match:
                    days = int(relative_match.group(1))
                    offset = -days if relative_match.group(2) in {"전", "앞"} else days
        try:
            parsed = (
                datetime.now(timezone(timedelta(hours=9))).date() + timedelta(days=offset)
                if offset is not None else date.fromisoformat(value)
            )
        except (ValueError, OverflowError):
            if allow_natural_date_time:
                return "날짜는 YYYY-MM-DD, 오늘·내일·모레, 또는 3일 후처럼 입력해 주세요."
            return "올바른 날짜를 입력해 주세요."
        start = DATE_PAIRS.get(name)
        if start and parsed < date.fromisoformat(values[start]):
            return f"{start}보다 이른 날짜는 사용할 수 없습니다."
        values[name] = parsed.isoformat()
    if name in TIMES:
        if allow_natural_date_time:
            normalized_time, time_error = _normalize_korean_time(value)
            if normalized_time:
                values[name] = normalized_time
                return ""
            if time_error:
                return time_error
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError:
            if allow_natural_date_time:
                return "오전·오후와 시간을 함께 입력해 주세요. 예: 오전 아홉 시, 오후 두 시 반, 또는 14:00."
            return "올바른 시각을 입력해 주세요."
    if name in {"총청구액", "신청금액", "교육비총액"}:
        if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)\s*원?", value):
            return "금액은 원 단위 숫자로 입력해 주세요."
        values[name] = value.removesuffix("원").strip()
    if name in {"사용일수", "휴가일수", "근무내역1_시간"}:
        number = value.removesuffix("일").removesuffix("시간").strip()
        if not re.fullmatch(r"\d+(?:\.\d+)?", number) or float(number) <= 0:
            return "0보다 큰 숫자로 입력해 주세요."
        values[name] = number
    return ""


def next_question(template: ReportTemplate, values: dict[str, str]) -> dict | None:
    required = template.required(values)
    for index, name in enumerate(required):
        error = validate_answer(
            name,
            values,
            allow_natural_date_time=True,
        ) if values.get(name) else ""
        hint = template.hints.get(name, "")
        if name == "직급":
            choices = list(JOB_GRADE_CHOICES)
        elif name in TIMES and error.endswith("중 하나를 선택해 주세요."):
            choices = error.removesuffix(" 중 하나를 선택해 주세요.").split(" 또는 ")
        else:
            choices = hint.split(" / ") if " / " in hint and "복수 선택" not in hint else []
        if name == "직급" and values.get(name, "").upper() in JOB_GRADE_CODES:
            values[name] = JOB_GRADE_CODES[values[name].upper()]
        if choices and values.get(name) and values[name] not in choices:
            matches = [choice for choice in choices if choice.split("(")[0].casefold() == values[name].casefold()]
            if len(matches) == 1:
                values[name] = matches[0]
            else:
                error = "보기 중 하나를 선택해 주세요."
        if values.get(name) and not error:
            continue
        if name in DATES:
            hint = "예) 2026-12-14, 오늘, 내일, 모레, 3일 후 (상대 날짜는 한국 시간 기준)"
        elif name in TIMES:
            hint = "예) 오전 아홉 시, 오후 두 시 반, 오후 두 시 삼십 분, 14:00. 오전·오후를 포함해 주세요."
        question = QUESTIONS[name]
        message = f"{template.title} · {index + 1}/{len(required)}\n"
        if error:
            message += error + " "
        return {
            "status": "needs_input", "next_field": name, "choices": choices,
            "message": message + question + (f"\n{hint}" if hint and not choices else ""),
            "missing_fields": [field for field in required if field == name or not values.get(field)],
        }
    return None


def fill_report_template(template: ReportTemplate, values: dict[str, str]) -> str:
    filled = dict(values)
    filled["작성일"] = values.get("작성일") or datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    filled["서명자"] = filled["성명"]
    if "사용일수" in filled:
        filled["이번신청"] = filled["사용일수"]

    def replace(match: re.Match[str]) -> str:
        return escape(filled.get(match[1].strip(), "")).replace("\n", "<br>")

    return PLACEHOLDER.sub(replace, template.source)
