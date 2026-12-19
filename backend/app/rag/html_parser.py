from dataclasses import dataclass
from html.parser import HTMLParser
import re


@dataclass(frozen=True)
class HtmlSection:
    heading: str
    text: str


@dataclass(frozen=True)
class ParsedPolicyHtml:
    title: str
    text: str
    sections: tuple[HtmlSection, ...]


class _PolicyParser(HTMLParser):
    _IGNORED = {"script", "style", "noscript", "svg", "template"}
    _BLOCK = {"p", "div", "li", "tr", "td", "th", "br", "section", "article"}
    _HEADING = {"h1", "h2", "h3", "h4"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.all_parts: list[str] = []
        self.section_parts: list[tuple[str, list[str]]] = [("문서 본문", [])]
        self._tag_stack: list[str] = []
        self._ignored_depth = 0
        self._in_title = False
        self._heading_tag: str | None = None
        self._heading_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._tag_stack.append(tag)
        if tag in self._IGNORED:
            self._ignored_depth += 1
        if self._ignored_depth:
            return
        if tag == "title":
            self._in_title = True
        if tag in self._HEADING:
            self._heading_tag = tag
            self._heading_parts = []
        if tag in self._BLOCK:
            self._append_text("\n")

    def handle_endtag(self, tag: str) -> None:
        if not self._tag_stack:
            return
        if tag in self._IGNORED:
            self._ignored_depth = max(0, self._ignored_depth - 1)
        if self._ignored_depth:
            return
        if tag == "title":
            self._in_title = False
        if tag == self._heading_tag:
            heading = _clean_text("".join(self._heading_parts))
            if heading:
                self.section_parts.append((heading, []))
            self._heading_tag = None
            self._heading_parts = []
        if tag in self._BLOCK:
            self._append_text("\n")
        for index in range(len(self._tag_stack) - 1, -1, -1):
            if self._tag_stack[index] == tag:
                del self._tag_stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        if self._in_title:
            self.title_parts.append(data)
        if self._heading_tag:
            self._heading_parts.append(data)
        self._append_text(data)

    def _append_text(self, value: str) -> None:
        self.all_parts.append(value)
        self.section_parts[-1][1].append(value)


def _clean_text(value: str) -> str:
    value = re.sub(r"[\t\r\f\v ]+", " ", value)
    value = re.sub(r" *\n *", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def parse_policy_html(source: str) -> ParsedPolicyHtml:
    parser = _PolicyParser()
    parser.feed(source)
    parser.close()
    clean_sections = tuple(
        HtmlSection(heading=heading, text=text)
        for heading, parts in parser.section_parts
        if (text := _clean_text("".join(parts)))
    )
    text = _clean_text("".join(parser.all_parts))
    if not text:
        raise ValueError("HTML 문서에서 검색할 본문을 찾지 못했습니다.")
    title = _clean_text("".join(parser.title_parts)) or "제목 없는 규정 문서"
    return ParsedPolicyHtml(title=title, text=text, sections=clean_sections)


def extract_html_text(source: str) -> str:
    """Compatibility helper for callers that only need visible document text."""
    return parse_policy_html(source).text
