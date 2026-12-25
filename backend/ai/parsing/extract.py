"""Turn PDF or DOCX bytes into plain text and hyperlinks."""
import io
import re
import zipfile
from dataclasses import dataclass, field

import docx
import pypdf
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from pypdf import apply_configuration

from ai.parsing.errors import ResumeParseError

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 15
# A DOCX is a zip archive: this stops a small file expanding to fill memory.
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
# Text is small; only images may be large. Millions of tiny elements would take minutes to read.
MAX_DOCX_XML_BYTES = 10 * 1024 * 1024
MAX_PDF_STREAM_BYTES = 10 * 1024 * 1024
MIN_TEXT_CHARS = 50
MAX_TEXT_CHARS = 200_000


@dataclass
class ExtractedText:
    text: str
    links: list[str] = field(default_factory=list)


def detect_mime_type(data: bytes) -> str:
    """Identify the file from its content; names and client headers can lie."""
    if not data:
        raise ResumeParseError("empty_file", "The file is empty.")
    if len(data) > MAX_FILE_BYTES:
        limit = MAX_FILE_BYTES // (1024 * 1024)
        raise ResumeParseError("file_too_large", f"The file is larger than {limit} MB.")
    if b"%PDF-" in data[:1024]:
        return PDF_MIME
    if data.startswith(b"PK"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" in archive.namelist():
                    return DOCX_MIME
        except zipfile.BadZipFile:
            pass
    raise ResumeParseError("unsupported_type", "Only PDF and DOCX resumes are supported.")


def extract(data: bytes) -> ExtractedText:
    mime_type = detect_mime_type(data)
    try:
        if mime_type == PDF_MIME:
            with apply_configuration(
                zlib_maximum_output_length=MAX_PDF_STREAM_BYTES, lzw_maximum_output_length=MAX_PDF_STREAM_BYTES):
                result = _extract_pdf(data)
        else:
            result = _extract_docx(data)
    except ResumeParseError:
        raise
    except Exception as exc:  # Malformed files raise many library-specific errors.
        raise ResumeParseError("corrupt_file", "The file is damaged and could not be read.") from exc
    if sum(ch.isalnum() for ch in result.text) < MIN_TEXT_CHARS:
        raise ResumeParseError(
            "no_text",
            "No readable text was found. Scanned or image-only resumes are not supported.",
        )
    if len(result.text) > MAX_TEXT_CHARS:
        raise ResumeParseError("too_much_text", "The document is too long to be a resume.")
    return result


def _extract_pdf(data: bytes) -> ExtractedText:
    reader = pypdf.PdfReader(io.BytesIO(data))
    # Some PDFs are encrypted with an empty password and open normally in viewers.
    if reader.is_encrypted and not reader.decrypt(""):
        raise ResumeParseError("password_protected", "The PDF is password-protected.")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ResumeParseError("too_many_pages", f"The PDF has more than {MAX_PDF_PAGES} pages.")

    pages, links = [], []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
        for ref in page.get("/Annots") or []:
            action = ref.get_object().get("/A")
            uri = action.get_object().get("/URI") if action else None
            if uri:
                links.append(str(uri))
    return ExtractedText("\n".join(pages), links)


def _extract_docx(data: bytes) -> ExtractedText:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        items = archive.infolist()
        xml_bytes = sum(item.file_size for item in items if item.filename.lower().endswith((".xml", ".rels")))
        if xml_bytes > MAX_DOCX_XML_BYTES or sum(item.file_size for item in items) > MAX_DOCX_UNCOMPRESSED_BYTES:
            raise ResumeParseError("file_too_large", "The document is too large when unpacked.")

    document = docx.Document(io.BytesIO(data))
    # Contact details are often placed in the page header.
    roots = [
        (section.header._element, section.header)
        for section in document.sections
        if not section.header.is_linked_to_previous
    ]
    roots.append((document.element.body, document))

    lines = []
    for root, parent in roots:
        # Walking the XML keeps document order and reaches tables and text boxes,
        # which document.paragraphs skips.
        for element in root.iter(qn("w:p")):
            if _is_fallback_copy(element):
                continue
            paragraph = Paragraph(element, parent)
            # Tabs separate columns, as in "Acme<tab>Pune" or "Engineer<tab>2020 - 2021".
            text = re.sub(r"(?<=[\w).])[ ]*\t\s*(?=\S)", " | ", paragraph.text)
            if text.strip() and _is_list_item(paragraph):
                text = f"• {text}"
            lines.append(text)

    parts = [document.part] + [section.header.part for section in document.sections]
    links = [
        rel.target_ref
        for part in dict.fromkeys(parts)
        for rel in part.rels.values()
        if rel.is_external and rel.reltype.endswith("/hyperlink")
    ]
    return ExtractedText("\n".join(lines), links)


def _is_fallback_copy(element) -> bool:
    """Word stores text boxes twice: once normally, once for old versions."""
    return any(parent.tag.endswith("}Fallback") for parent in element.iterancestors())


def _is_list_item(paragraph) -> bool:
    properties = paragraph._p.pPr
    if properties is not None and properties.numPr is not None:
        return True
    return bool(paragraph.style and (paragraph.style.name or "").startswith("List"))
