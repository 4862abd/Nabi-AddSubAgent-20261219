from dataclasses import dataclass
from io import BytesIO
import re

from pypdf import PdfReader


@dataclass(frozen=True)
class PdfSection:
    heading: str
    text: str


@dataclass(frozen=True)
class ParsedPolicyPdf:
    title: str
    text: str
    sections: tuple[PdfSection, ...]
    page_count: int


def _clean_text(value: str) -> str:
    value = re.sub(r"[\t\r\f\v ]+", " ", value)
    value = re.sub(r" *\n *", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def parse_policy_pdf(source: bytes) -> ParsedPolicyPdf:
    try:
        reader = PdfReader(BytesIO(source), strict=True)
        if reader.is_encrypted:
            raise ValueError("암호가 설정된 PDF는 색인할 수 없습니다.")
        page_texts = [_clean_text(page.extract_text() or "") for page in reader.pages]
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("정상적인 PDF 파일을 읽지 못했습니다.") from exc

    sections = tuple(
        PdfSection(heading=f"{page_number}페이지", text=text)
        for page_number, text in enumerate(page_texts, start=1)
        if text
    )
    full_text = _clean_text("\n\n".join(section.text for section in sections))
    if not full_text:
        raise ValueError("PDF에서 검색할 텍스트를 찾지 못했습니다. 스캔 PDF는 OCR을 지원하지 않습니다.")
    metadata_title = reader.metadata.title if reader.metadata else None
    title = _clean_text(metadata_title or "") or "제목 없는 규정 문서"
    return ParsedPolicyPdf(title=title, text=full_text, sections=sections, page_count=len(reader.pages))
