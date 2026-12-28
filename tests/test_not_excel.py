"""Files named .xls or .csv that are something else, and errors written in the cells. Values are invented."""
import pandas as pd
import pytest

from geochem.recognizer import load

HEAD = ["Sample", "SiO2 (%)", "TiO2 (%)", "Al2O3 (%)", "MgO (%)", "Zr (ppm)"]
ROWS = [["BC-1", 48.2, 1.1, 15.0, 7.5, 90], ["BC-2", 52.4, 1.4, 14.2, 6.1, 120], ["BC-3", 61.0, 0.8, 16.3, 2.9, 210]]


def check(path):
    df = load(path).canonical_df()
    assert list(df["Sample"]) == ["BC-1", "BC-2", "BC-3"] and list(df["SiO2"]) == [48.2, 52.4, 61.0] and list(df["Zr"]) == [90, 120, 210]


def html(rows, tag="td"):
    return "".join("<tr>" + "".join(f"<{tag}>{v}</{tag}>" for v in row) + "</tr>\n" for row in rows)


@pytest.mark.parametrize("before, encoding", [("", "utf-8"), ("<table><tr><td>Laboratoire de géochimie</td></tr></table>", "cp1252"), ("", "utf-16")])
def test_a_web_page_named_xls(tmp_path, before, encoding):
    path = tmp_path / "export.xls"
    path.write_bytes(f"<html><head><style>td {{color: red}}</style></head><body>{before}<table border=1>{html([HEAD], 'th')}{html(ROWS)}</table></body></html>".encode(encoding))
    check(path)


def test_a_page_with_cells_over_several_columns(tmp_path):
    path = tmp_path / "export.xls"
    path.write_text(f"<table><tr><td></td><td colspan=4>Majors</td><td>Trace</td></tr>{html([HEAD])}"
                    + "".join(f"<tr><td>{r[0]}<br></td>" + "".join(f"<td>&nbsp;{v}</td>" for v in r[1:]) + "</tr>" for r in ROWS) + "</table>")
    check(path)


def test_the_xml_of_excel_2003(tmp_path):
    def row(values):
        return "<Row>" + "".join(f'<Cell><Data ss:Type="{"String" if isinstance(v, str) else "Number"}">{v}</Data></Cell>' for v in values) + "</Row>"
    path = tmp_path / "export.xls"
    path.write_text('<?xml version="1.0"?>\n<?mso-application progid="Excel.Sheet"?>\n<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" '
                    'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="Results"><Table>'
                    + row(HEAD) + "".join(row(r) for r in ROWS[:2]) + '<Row><Cell><Data ss:Type="String">BC-3</Data></Cell><Cell><Data ss:Type="Number">61.0</Data></Cell>'
                    '<Cell ss:Index="4"><Data ss:Type="Number">16.3</Data></Cell><Cell ss:Index="6"><Data ss:Type="Number">210</Data></Cell></Row></Table></Worksheet></Workbook>')
    check(path)
    df = load(path).canonical_df()
    assert pd.isna(df["TiO2"][2]) and df["Al2O3"][2] == 16.3                    # a cell that is not there does not shift the others


@pytest.mark.parametrize("sep", ["\t", ";", ","])
def test_a_text_named_xls(tmp_path, sep):
    path = tmp_path / "export.xls"
    path.write_text("\n".join(sep.join(map(str, row)) for row in [HEAD, *ROWS]))
    check(path)


def test_a_workbook_named_csv(tmp_path):
    pd.DataFrame(ROWS, columns=HEAD).to_excel(tmp_path / "a.xlsx", index=False)
    check((tmp_path / "a.xlsx").rename(tmp_path / "a.csv"))


def test_a_page_without_a_table_is_refused_with_a_reason(tmp_path):
    path = tmp_path / "export.xls"
    path.write_text("<html><body><p>Session expired, log in</p></body></html>")
    with pytest.raises(ValueError, match="page web"):
        load(path)


@pytest.mark.parametrize("cell", ["{} ± {}", "{}±{}", "{} +/- {}"])
def test_the_error_written_in_the_cell(tmp_path, cell):
    path = tmp_path / "gun.csv"
    path.write_text("Sample,Zr (ppm),Sr (ppm),Rb (ppm),Note\n" + "\n".join(
        f"S{i},{cell.format(100 + i, 5)},{cell.format(200, 8)},{30 + i},ok" for i in range(5)) + "\nS5,< LOD,210,31,\n")
    data = load(path)
    df, errors = data.canonical_df(), data.errors()
    assert list(df["Zr"][:2]) == [100, 101] and list(errors["Zr"][:2]) == [5, 5] and errors["Sr"][0] == 8
    assert pd.isna(errors["Zr"][5]) and "Rb" not in errors


def test_an_error_in_percent_in_the_cell(tmp_path):
    path = tmp_path / "gun.csv"
    path.write_text("Sample;Zr (ppm);Y (ppm)\n" + "\n".join(f"S{i};200,5 ± 10%;30 ± 0,5" for i in range(4)))
    data = load(path)
    assert data.canonical_df()["Zr"][0] == 200.5 and data.errors()["Zr"][0] == pytest.approx(20.05) and data.errors()["Y"][0] == 0.5


def _ods(path, rows):
    """The least a spreadsheet of LibreOffice holds."""
    import zipfile
    cells = lambda row: "".join(f'<table:table-cell office:value-type="string"><text:p>{v}</text:p></table:table-cell>' if isinstance(v, str)
                                else f'<table:table-cell office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>' for v in row)
    with zipfile.ZipFile(path, "w") as book:
        book.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        book.writestr("META-INF/manifest.xml", '<?xml version="1.0"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0">'
                      '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/></manifest:manifest>')
        book.writestr("content.xml", '<?xml version="1.0" encoding="UTF-8"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                      'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:spreadsheet>'
                      '<table:table table:name="Feuille1">' + "".join(f"<table:table-row>{cells(r)}</table:table-row>" for r in rows)
                      + "</table:table></office:spreadsheet></office:body></office:document-content>")


def test_a_spreadsheet_of_libreoffice(tmp_path):
    _ods(tmp_path / "a.ods", [HEAD, *ROWS])
    check(tmp_path / "a.ods")


@pytest.mark.parametrize("name", ["run.dat", "run.asc", "run.prn", "RUN.XLS", "run"])
def test_a_text_under_any_name(tmp_path, name):
    (tmp_path / name).write_text("\n".join("\t".join(map(str, row)) for row in [HEAD, *ROWS]))
    check(tmp_path / name)
