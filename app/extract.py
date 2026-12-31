import io
import zipfile

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".txt"):
        return data.decode("utf-8", errors="replace")
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages[:30])
    if name.endswith(".docx"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 40 * 1024 * 1024:
                raise ValueError("file too large when unpacked")
        body = Document(io.BytesIO(data)).element.body
        # every paragraph, including the ones inside tables
        return "\n".join("".join(t.text or "" for t in p.iter(qn("w:t")))
                         for p in body.iter(qn("w:p")))
    raise ValueError("unsupported type")
