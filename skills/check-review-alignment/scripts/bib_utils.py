#!/usr/bin/env python3
"""
bib_utils.py - BibTeX 解析与（可选）PDF 摘要段抽取

注意：
- 仅做确定性抽取；抽取失败应降级而非中断
"""

from __future__ import annotations

import re
import warnings
from importlib import import_module
from pathlib import Path
from typing import Dict, List, Optional


_HEADER = re.compile(r"(?m)(?:^|(?<=[})]))[ \t]*@([\w-]+)\s*[{(]")
_KEY = re.compile(r"\s*([^,{}()\s=]+)\s*(?:,|(?=[})]))")
_FIELD = re.compile(r"\s*([\w:.-]+)\s*=\s*")
_SEPARATOR = re.compile(r"\s*(?:,\s*|$)")
_MONTH = re.compile(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", re.I)


def _end_group(text: str, start: int) -> int:
    """Return the offset after a balanced BibTeX entry or literal."""
    opener = text[start]
    closer = {"{": "}", "(": ")", '"': '"'}[opener]
    depth = 0
    quoted = False
    i = start + 1
    while i < len(text):
        char = text[i]
        if char == "\\":
            i += 2
            continue
        if depth == 0 and not quoted and char == closer:
            return i + 1
        if char == "{":
            depth += 1
        elif char == "}" and depth:
            depth -= 1
        elif opener == "(" and char == '"' and depth == 0:
            quoted = not quoted
        i += 1
    raise ValueError("括号或引号未闭合")


def _literal_fields(body: str) -> Dict[str, str]:
    fields = {}
    pos = 0
    while pos < len(body):
        field = _FIELD.match(body, pos)
        if not field or field.end() == len(body):
            raise ValueError("字段缺少名称或值")
        name = field[1].lower()
        if name in fields:
            raise ValueError(f"字段 {name} 重复")
        start = field.end()
        if body[start] in '{"':
            end = _end_group(body, start)
            fields[name] = body[start + 1:end - 1]
        elif name == "month" and (month := _MONTH.match(body, start)):
            end = month.end()
            fields[name] = month[0]
        elif body[start].isdigit():
            end = start
            while end < len(body) and body[end].isdigit():
                end += 1
            fields[name] = body[start:end]
        else:
            raise ValueError(f"字段 {name} 使用了宏或不支持的值")
        separator = _SEPARATOR.match(body, end)
        if not separator:
            raise ValueError(f"字段 {name} 含拼接表达式或缺少分隔符")
        pos = separator.end()
    if not fields:
        raise ValueError("没有可解析的字段")
    return fields


def _library_entries(text: str, report) -> Dict[str, dict]:
    import bibtexparser  # type: ignore

    entries = {}

    def reject(key, reason):
        report(f"BibTeX {key} 解析不完整（{reason}），请核对原文。")
        entries[key] = {"_parse_error": reason}

    if not hasattr(bibtexparser, "parse_string"):  # 1.x
        for entry in bibtexparser.loads(text).entries:
            key = entry.get("ID") or entry.get("id")
            if key in entries:
                reject(key, "引用键重复")
            elif key:
                entries[key] = {k.lower(): v for k, v in entry.items()}
        return entries

    library = bibtexparser.parse_string(text)  # 2.x resolves simple @string references.
    if len({s.key.casefold() for s in library.strings}) != len(library.strings):
        report("BibTeX 字符串宏重名，无法确定宏引用，改用内置解析器。")
        return {}
    for entry in library.entries:
        fields = {}
        for field in entry.fields:
            name = field.key.lower()
            if name in fields:
                reject(entry.key, f"字段 {name} 重复")
                break
            if field.enclosing == "no-enclosing" and not (name == "month" and _MONTH.fullmatch(field.value)):
                reject(entry.key, f"字段 {name} 含未解析的宏或拼接表达式")
                break
            fields[name] = field.value
        else:
            if fields:
                entries[entry.key] = fields
            else:
                reject(entry.key, "没有可解析的字段")

    # A duplicate appears here in addition to the first, apparently valid entry.
    for block in library.failed_blocks:
        raw = (block.raw or "").lstrip()
        header = _HEADER.match(raw)
        key = _KEY.match(raw, header.end()) if header else None
        if not key or header[1].lower() in {"comment", "preamble", "string"}:
            # An ambiguous string definition can affect other entries.
            report(f"BibTeX 含无法定位的错误块（{type(block).__name__}），改用内置解析器。")
            return {}
        reason = "引用键重复" if type(block).__name__ == "DuplicateBlockKeyBlock" else type(block).__name__
        reject(key[1], reason)
    return entries


def parse_bib_file(bib_path: Path, issues: Optional[List[str]] = None) -> Dict[str, dict]:
    """解析 BibTeX 为 dict[bibkey -> fields(lowercase)]."""
    text = bib_path.read_text(encoding="utf-8-sig", errors="replace")
    report = issues.append if issues is not None else warnings.warn
    if "\ufffd" in text:
        report("BibTeX 含替换字符，请核对文件编码和字段原文。")
    try:
        entries = _library_entries(text, report)
        if entries:
            return entries
    except Exception as exc:
        report(f"bibtexparser 不可用或解析失败（{type(exc).__name__}），使用内置简化解析。")
    else:
        report("bibtexparser 未返回可直接采用的条目，使用内置简化解析。")

    entries = {}
    pos = 0
    while header := _HEADER.search(text, pos):
        pos = header.end()
        kind = header[1].lower()
        special = kind in {"comment", "preamble", "string"}
        key_match = None if special else _KEY.match(text, pos)
        key = key_match[1] if key_match else ""
        try:
            end = _end_group(text, pos - 1)
            pos = end
            if special:
                continue
            if not key_match:
                raise ValueError("无法识别引用键")
            if key in entries:
                raise ValueError("引用键重复")
            entries[key] = _literal_fields(text[key_match.end():end - 1].strip())
        except ValueError as exc:
            line = text.count("\n", 0, header.start()) + 1
            report(f"BibTeX 第 {line} 行 {key or kind} 解析不完整（{exc}），请核对原文。")
            if key:
                entries[key] = {"_parse_error": str(exc)}
    return entries


def find_pdf_for_entry(entry: dict, base_dir: Path) -> Optional[Path]:
    """从 bib entry 的 file/pdf/url 字段里尽力解析出本地 PDF 路径。"""
    file_field = entry.get("file") or entry.get("pdf") or entry.get("url")
    if not file_field:
        return None
    raw = str(file_field)

    # 常见 BibTeX `file` 字段格式：
    # - "/abs/path/to/paper.pdf"
    # - "relative/paper.pdf"
    # - "/abs/path/paper.pdf:PDF" (Zotero)
    # - "C:\\path\\paper.pdf:PDF" (Windows)
    # - 多附件用 ';' 分隔
    parts = [p.strip() for p in raw.split(";") if p.strip()]
    for part in parts or [raw.strip()]:
        m = re.search(r"(?P<path>(?:[A-Za-z]:)?[^;]*?\.pdf)", part, re.IGNORECASE)
        candidate = (m.group("path") if m else part).strip().strip("{}").strip()
        candidate = candidate.lstrip(":")  # Zotero 有时会多一个 ':'
        if not candidate:
            continue

        p = Path(candidate)
        if not p.is_absolute():
            p = base_dir / p

        if p.exists() and p.suffix.lower() == ".pdf":
            return p

    return None


def extract_pdf_text(pdf_path: Path, max_pages: int, warnings: List[str]) -> str:
    """抽取 PDF 前 max_pages 页文本；失败则返回空串并写 warnings。"""
    if not pdf_path.exists():
        return ""

    try:
        import pdfplumber  # type: ignore

        text_parts: List[str] = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages[:max_pages]:
                text_parts.append(page.extract_text() or "")
        text = "\n".join(text_parts).strip()
        if text:
            return text
    except Exception as e:
        warnings.append(f"pdfplumber 不可用或解析失败: {e}")

    for package in ("pypdf", "PyPDF2"):
        try:
            reader = import_module(package).PdfReader(str(pdf_path))
            texts = []
            for idx, page in enumerate(reader.pages):
                if idx >= max_pages:
                    break
                try:
                    texts.append(page.extract_text() or "")
                except Exception as inner:
                    warnings.append(f"{package} 解析第 {idx+1} 页失败: {inner}")
            text = "\n".join(texts).strip()
            if text:
                return text
        except Exception as exc:
            warnings.append(f"{package} 不可用或解析失败: {exc}")
    warnings.append(f"{pdf_path.name} 未提取到 PDF 正文，请核对原文。")
    return ""

