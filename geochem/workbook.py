"""
The sheets of a file (Excel, LibreOffice), whatever its name says. Software of instruments and of laboratories often
writes ".xls" on a web page, on the XML of Excel 2003 or on a plain text.
"""
from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ElementTree
from html.parser import HTMLParser

import pandas as pd

EXCEL, PAGE, XML, TEXT = "excel", "page", "xml", "text"
_NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def kind(data: bytes) -> str:
    if data[:2] == b"PK" or data[:4] == b"\xd0\xcf\x11\xe0":
        return EXCEL
    start = _decoded(data[:4000]).lstrip("\ufeff \t\r\n").lower()
    if not start.startswith("<"):
        return TEXT
    if "urn:schemas-microsoft-com:office:spreadsheet" in start and "<html" not in start:
        return XML
    return PAGE if re.search(r"<(?:!doctype html|html|head|body|table|meta|div)\b", start) else TEXT


def _decoded(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        return data.decode("utf-8-sig", errors="ignore") if e.start > len(data) - 4 else data.decode("cp1252", errors="replace")


def _cell(text: str):
    text = " ".join(text.split())
    return None if not text else float(text) if _NUMBER.fullmatch(text) else text


def _frame(rows: list[list]) -> pd.DataFrame:
    wide = max(map(len, rows), default=0)
    return pd.DataFrame([row + [None] * (wide - len(row)) for row in rows], dtype=object)


class _Tables(HTMLParser):
    """Each <table> as rows. One inside another is a table of its own."""

    def __init__(self):
        super().__init__()
        self.found, self.open, self.below = [], [], []        # below: {column: rows still covered by a cell above}
        self.text = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.found.append([])
            self.open.append(self.found[-1])
            self.below.append({})
        elif tag == "tr" and self.open:
            self._close()
            self.open[-1].append([])
            self._covered()
        elif tag in ("td", "th") and self.open:
            self._close()
            if not self.open[-1]:
                self.open[-1].append([])
            size = {name: int(value) if (value or "").strip().isdigit() else 1 for name, value in attrs if name in ("colspan", "rowspan")}
            self.text, self.size = [], (min(size.get("colspan", 1), 1000), size.get("rowspan", 1))
        elif tag == "br" and self.text is not None:
            self.text.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th", "tr", "table"):
            self._close()
        if tag == "table" and self.open:
            self.open.pop()
            self.below.pop()

    def handle_data(self, data):
        if self.text is not None:
            self.text.append(data)

    def _covered(self):
        row, below = self.open[-1][-1], self.below[-1]
        while below.get(len(row), 0) > 0:
            below[len(row)] -= 1
            row.append(None)

    def _close(self):
        if self.text is None or not self.open:
            return
        row, (across, down) = self.open[-1][-1], self.size
        for k in range(max(across, 1)):
            if down > 1:
                self.below[-1][len(row)] = down - 1
            row.append(_cell("".join(self.text)) if k == 0 else None)
        self.text = None
        self._covered()


def _of_page(text: str) -> dict[str, pd.DataFrame]:
    parser = _Tables()
    parser.feed(text)
    parser.close()
    tables = [rows for rows in parser.found if len(rows) > 1 and max(map(len, rows)) > 1]
    if not tables:
        raise ValueError("c'est une page web sans tableau. Télécharge de nouveau le fichier depuis le logiciel ou le site qui le donne")
    return {f"Tableau {i}" if len(tables) > 1 else "Tableau": _frame(rows) for i, rows in enumerate(tables, 1)}


def _of_xml(data: bytes) -> dict[str, pd.DataFrame]:
    space = "{urn:schemas-microsoft-com:office:spreadsheet}"
    try:
        book = ElementTree.fromstring(data.strip())
    except ElementTree.ParseError as e:
        raise ValueError("ce fichier XML d'Excel est abîmé. Ouvre-le dans ton tableur et enregistre-le en .xlsx") from e
    sheets = {}
    for i, sheet in enumerate(book.iter(f"{space}Worksheet"), 1):
        rows = []
        for row in sheet.iter(f"{space}Row"):
            at = int(row.get(f"{space}Index", len(rows) + 1))
            rows += [[] for _ in range(min(at - 1 - len(rows), 100000))]
            cells = []
            for cell in row.iter(f"{space}Cell"):
                cells += [None] * min(int(cell.get(f"{space}Index", len(cells) + 1)) - 1 - len(cells), 10000)
                value = cell.find(f"{space}Data")
                cells.append(None if value is None else _cell("".join(value.itertext())))
                cells += [None] * int(cell.get(f"{space}MergeAcross", 0))
            rows.append(cells)
        if rows:
            sheets[sheet.get(f"{space}Name", f"Feuille {i}")] = _frame(rows)
    return sheets


def sheets(path, said: str) -> dict[str, pd.DataFrame]:
    """{name: every cell of the sheet, without header}, for a file of this kind()."""
    if said == PAGE:
        return _of_page(_decoded(path.read_bytes()))
    if said == XML:
        return _of_xml(path.read_bytes())
    found = {}
    # named, because the default engines depend on the pandas version
    engine = "openpyxl" if zipfile.is_zipfile(path) and "xl/workbook.xml" in zipfile.ZipFile(path).namelist() else "calamine"
    with open(path, "rb") as file, pd.ExcelFile(file, engine=engine) as book:
        for name in book.sheet_names:
            try:
                found[name] = pd.read_excel(book, sheet_name=name, header=None)
            except AttributeError:                       # a sheet that is only a chart
                continue
    return found
