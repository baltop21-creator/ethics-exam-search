"""Conservative display formatting for the original archive text.

These helpers do not rewrite the CSV or try to repair OCR wording. Callers
must escape the returned strings if they insert them into HTML.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any


_ANSWER_TRANSLATION = str.maketrans("⓵⓶⓷⓸⓹", "①②③④⑤")
_CHOICES = "①②③④⑤⓵⓶⓷⓸⓹"


def _text(value: Any) -> str:
    """Treat absent CSV cells and numeric NaN as empty display strings."""
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    return str(value).strip()


def split_tags(value: Any) -> list[str]:
    """Return hash-prefixed labels, retaining spaces inside hashtag labels.

    A hash starts a new tag: ``#유가 #이상적 인간상`` contains two tags.
    Legacy rows without hashes still use whitespace as their delimiter.
    Commas/semicolons are only delimiters in those legacy rows; punctuation
    inside a hashtag is left unchanged.
    """
    text = _text(value)
    if not text:
        return []
    if "#" in text:
        prefix, *pieces = text.split("#")
        labels = re.split(r"[\s,;]+", prefix.strip()) if prefix.strip() else []
        labels.extend(piece.strip() for piece in pieces if piece.strip())
    else:
        labels = re.split(r"[\s,;]+", text)
    return [f"#{label}" for label in labels if label]


def format_answer(value: Any) -> str:
    """Unify the two circled-answer glyph sets without changing the answer."""
    return _text(value).translate(_ANSWER_TRANSLATION)


def _remove_repeated_answer(text: str, answer: str) -> str:
    # Only remove a terminal, whitespace-separated answer label when it
    # matches the separately supplied single-choice answer. Keep conflicts.
    if answer not in "①②③④⑤" or len(answer) != 1:
        return text
    match = re.search(r"(?:^|\s+)정답\s*([①②③④⑤⓵⓶⓷⓸⓹])\s*[.]?\s*$", text)
    if match and format_answer(match.group(1)) == answer:
        return text[: match.start()].rstrip()
    return text


def split_explanation(row: Mapping[str, Any]) -> tuple[str, str]:
    """Return answer/wrong-answer text while preserving source wording.

    The known 20140612 extraction places the ``오답피하기`` heading in the
    answer field. Split only when the separate wrong-answer field is empty,
    exactly one heading occurs, and its following text starts with a choice
    label. Other questionable extraction remains visible for manual review.
    """
    explanation = _text(row.get("정답 해설"))
    wrong = _text(row.get("오답피하기"))
    if not wrong:
        headings = list(re.finditer(r"오답\s*피하기\s*[:：]?", explanation))
        if len(headings) == 1:
            heading = headings[0]
            following = explanation[heading.end() :].strip()
            if re.match(rf"(?:[{_CHOICES}]|[ㄱ-ㅎ]\s*[.)])", following):
                wrong = following
                explanation = explanation[: heading.start()].rstrip()
    answer = format_answer(row.get("정답"))
    return _remove_repeated_answer(explanation, answer), wrong


def format_explanation(value: Any) -> str:
    """Add paragraph breaks at choice labels without paraphrasing the text.

    Single PDF line wraps become spaces so the browser can wrap each
    paragraph. Existing blank-line paragraphs and choice boundaries remain.
    Grouped choices such as ``①, ③, ④`` and inline references such as
    ``선택지 ①`` stay together; no Korean spacing is inferred or corrected.
    """
    text = _text(value).replace("\r\n", "\n").replace("\r", "\n")
    if not text:
        return ""
    # Whitespace-only blank lines still mark a paragraph boundary.
    text = re.sub(r"\n[ \t]+(?=\n)", "\n", text)
    # A label on a new source line is unambiguous; retain its full content.
    label = rf"(?:[{_CHOICES}]|[ㄱ-ㅎ]\s*[.)])"
    text = re.sub(rf"\n[ \t]*(?={label})", "\n\n", text)
    # Some extracted rows put complete choices on one line. Separate only
    # after sentence punctuation, never at a comma within a choice group.
    text = re.sub(rf"(?<=[.!?。])[ \t]+(?={label})", "\n\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return re.sub(r"(?<!\n)\n(?!\n)", " ", text).strip()
