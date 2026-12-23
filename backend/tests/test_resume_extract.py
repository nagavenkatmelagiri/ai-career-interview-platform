import io
import zipfile
from pathlib import Path

import docx
import pypdf
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from ai.parsing import extract as extract_module
from ai.parsing.clean import clean_text
from ai.parsing.errors import ResumeParseError
from ai.parsing.extract import DOCX_MIME, PDF_MIME, detect_mime_type, extract

FIXTURES = Path(__file__).parent / "fixtures" / "resumes"
FILLER = "Backend developer with several years of experience building web services."


def docx_bytes(document):
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def pdf_bytes(writer):
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def blank_pdf(pages=1, password=None):
    writer = pypdf.PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=600, height=800)
    if password:
        writer.encrypt(password)
    return pdf_bytes(writer)


def error_code(data):
    with pytest.raises(ResumeParseError) as caught:
        extract(data)
    return caught.value.code


def test_pdf_text_and_hidden_link_targets():
    result = extract((FIXTURES / "single_column.pdf").read_bytes())
    assert "Acme Technologies" in result.text
    assert "https://www.linkedin.com/in/priya-sharma-example" in result.links


def test_docx_reads_header_tables_text_boxes_and_lists_in_order():
    document = docx.Document()
    document.sections[0].header.paragraphs[0].text = "jane@example.com"
    document.add_paragraph(FILLER)
    document.add_table(rows=1, cols=2).rows[0].cells[1].text = "Inside table"
    document.add_paragraph("Shipped feature", style="List Bullet")
    box = "<w:txbxContent><w:p><w:r><w:t>Inside box</w:t></w:r></w:p></w:txbxContent>"
    document.add_paragraph()._p.append(parse_xml(
        f'<w:r {nsdecls("w")} xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        f"<mc:AlternateContent><mc:Choice>{box}</mc:Choice><mc:Fallback>{box}</mc:Fallback>"
        "</mc:AlternateContent></w:r>"))

    lines = [line for line in extract(docx_bytes(document)).text.split("\n") if line.strip()]

    assert lines == ["jane@example.com", FILLER, "Inside table", "• Shipped feature", "Inside box"]


def test_type_is_detected_from_content():
    assert detect_mime_type(blank_pdf()) == PDF_MIME
    assert detect_mime_type(docx_bytes(docx.Document())) == DOCX_MIME


def test_unusable_files_have_specific_errors():
    other_zip = io.BytesIO()
    with zipfile.ZipFile(other_zip, "w") as archive:
        archive.writestr("xl/workbook.xml", "x")

    assert error_code(b"") == "empty_file"
    assert error_code(b"plain text resume") == "unsupported_type"
    assert error_code(b"PK\x03\x04 broken zip") == "unsupported_type"
    assert error_code(other_zip.getvalue()) == "unsupported_type"
    assert error_code(b"%PDF-1.7 garbage") == "corrupt_file"
    assert error_code(blank_pdf()) == "no_text"
    assert error_code(blank_pdf(password="secret")) == "password_protected"
    assert error_code(blank_pdf(pages=extract_module.MAX_PDF_PAGES + 1)) == "too_many_pages"
    assert error_code(b"%PDF-" + b"0" * extract_module.MAX_FILE_BYTES) == "file_too_large"


def test_docx_that_expands_too_much_is_rejected(monkeypatch):
    monkeypatch.setattr(extract_module, "MAX_DOCX_UNCOMPRESSED_BYTES", 1000)
    document = docx.Document()
    document.add_paragraph(FILLER)
    assert error_code(docx_bytes(document)) == "file_too_large"


@pytest.mark.parametrize("raw, cleaned", [
    ("certi\ufb01ed\u00a0engineer", "certified engineer"),
    ("2019 \u2013 2021", "2019 - 2021"),
    ("a\x00b\u200bc\ud800d", "abcd"),
    ("\u25cf  Built APIs\n- Wrote tests\n\uf0b7Led team", "• Built APIs\n• Wrote tests\n• Led team"),
    ("\u2022\nBuilt APIs", "• Built APIs"),
    ("one\r\n\n\n\n  two\tthree ", "one\n\ntwo three"),
    ("Node-based tools", "Node-based tools"),
])
def test_clean_text(raw, cleaned):
    assert clean_text(raw) == cleaned
