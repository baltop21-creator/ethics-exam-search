"""Literal, normalized search for the life-and-ethics question archive.

The helpers only transform data in memory. They do not load files, make network
requests, or depend on Streamlit, so cached data and search behavior can be
checked independently from the UI.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

import pandas as pd


_SYNONYMS = (("분배적정의", "분배정의"), ("영구평화론", "영구평화"))
_SEARCH_COLUMNS = ("_search_tags", "_search_explanations")


def _normalize(value: object) -> str:
    """Normalize spelling without interpreting the text as a regular expression."""
    if pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = re.sub(r"\s+", "", text)
    for variant, canonical in _SYNONYMS:
        text = text.replace(variant, canonical)
    return text


def _text_column(df: pd.DataFrame, name: str) -> pd.Series:
    if name in df.columns:
        return df[name].map(_normalize)
    return pd.Series("", index=df.index, dtype=object)


def _question_id(value: object) -> str:
    if pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKC", str(value)).strip()
    # A CSV column with missing values is often inferred as floats by pandas.
    if re.fullmatch(r"\d+\.0", text):
        text = text[:-2]
    return text


def prepare_search_data(df: pd.DataFrame) -> pd.DataFrame:
    """Copy CSV data and add id, year, month, qnum and normalized search fields.

    ``문항 번호`` must contain valid eight-digit identifiers (YYYYMMQQ), with
    month 06, 09 or 11 and a positive question number. Missing optional text
    fields are treated as empty. Invalid identifiers fail explicitly rather
    than silently attaching a question to the wrong exam.
    """
    if "문항 번호" not in df.columns:
        raise ValueError("검색 자료에 '문항 번호' 열이 없습니다.")

    result = df.copy()
    result["id"] = result["문항 번호"].map(_question_id)
    valid = result["id"].str.fullmatch(r"[0-9]{4}(?:06|09|11)[0-9]{2}", na=False)
    valid &= result["id"].str[-2:].ne("00")
    if not valid.all():
        raise ValueError("문항 번호는 YYYYMMQQ 형식의 유효한 8자리여야 합니다.")

    result["year"] = result["id"].str[:4]
    result["month"] = result["id"].str[4:6]
    result["qnum"] = result["id"].str[6:8].astype(int)
    result["_search_tags"] = _text_column(result, "키워드 태그")
    # Keep fields separate so a query cannot match the end of one field plus
    # the beginning of another. Whitespace is normalized before joining.
    result["_search_explanations"] = (
        _text_column(result, "정답 해설") + "\x1f" + _text_column(result, "오답피하기")
    )
    return result


def _selected(values: Iterable[object] | object | None, *, month: bool = False) -> list[str]:
    if values is None:
        return []
    if isinstance(values, (str, int)):
        values = [values]
    normalized = [_normalize(value) for value in values]
    return [value.zfill(2) if month else value for value in normalized if value]


def filter_questions(
    df: pd.DataFrame,
    query: str = "",
    years: Iterable[object] | None = None,
    months: Iterable[object] | None = None,
    include_explanations: bool = False,
) -> pd.DataFrame:
    """Return matching rows, latest exam and question ID first.

    A comma separates AND terms: ``칸트, 영구 평화`` requires both terms.
    Spaces within a term are ignored: ``해외 원조`` matches ``해외원조``.
    Every term searches tags and the question ID as literal text; the optional
    explanation scope also searches ``정답 해설`` and ``오답피하기``. Empty
    query/filters return all rows. The input frame is never modified.
    """
    required = {"id", "year", "month", "qnum", *_SEARCH_COLUMNS}
    data = df if required.issubset(df.columns) else prepare_search_data(df)
    mask = pd.Series(True, index=data.index, dtype=bool)

    selected_years = _selected(years)
    selected_months = _selected(months, month=True)
    if selected_years:
        mask &= data["year"].isin(selected_years)
    if selected_months:
        mask &= data["month"].isin(selected_months)

    query_text = "" if query is None else unicodedata.normalize("NFKC", str(query))
    terms = [_normalize(term) for term in query_text.split(",")]
    for term in dict.fromkeys(term for term in terms if term):
        term_mask = data["_search_tags"].str.contains(term, regex=False, na=False)
        term_mask |= data["id"].str.contains(term, regex=False, na=False)
        if include_explanations:
            term_mask |= data["_search_explanations"].str.contains(term, regex=False, na=False)
        mask &= term_mask

    return data.loc[mask].sort_values("id", ascending=False, kind="stable").copy()
