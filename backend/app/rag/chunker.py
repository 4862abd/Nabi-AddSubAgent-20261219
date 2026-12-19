from dataclasses import dataclass
import re

from app.rag.pdf_parser import PdfSection


@dataclass(frozen=True)
class PolicyChunk:
    text: str
    heading: str
    chunk_index: int


def chunk_sections(sections: tuple[PdfSection, ...], max_chars: int) -> list[PolicyChunk]:
    chunks: list[PolicyChunk] = []
    for section in sections:
        paragraphs = [part.strip() for part in re.split(r"\n+", section.text) if part.strip()]
        current = ""
        for paragraph in paragraphs:
            if len(paragraph) > max_chars:
                if current:
                    chunks.append(PolicyChunk(current, section.heading, len(chunks)))
                    current = ""
                for start in range(0, len(paragraph), max_chars):
                    chunks.append(PolicyChunk(paragraph[start:start + max_chars], section.heading, len(chunks)))
                continue
            if current and len(current) + len(paragraph) + 1 > max_chars:
                chunks.append(PolicyChunk(current, section.heading, len(chunks)))
                current = paragraph
            else:
                current = f"{current}\n{paragraph}" if current else paragraph
        if current:
            chunks.append(PolicyChunk(current, section.heading, len(chunks)))
    return chunks
