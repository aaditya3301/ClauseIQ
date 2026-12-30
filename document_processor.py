"""Extract bounded, labelled passages. Each request owns its own document."""
import ipaddress
import socket
from html.parser import HTMLParser
from io import BytesIO
from zipfile import ZipFile

import httpx
from docx import Document
from docx.table import Table
from fastapi import HTTPException
from pypdf import PdfReader

import config


class HTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def download(url):
    try:
        target = httpx.URL(url)
        if (target.scheme != "https" or target.host not in config.HOSTS
                or target.port not in (None, 443) or target.userinfo):
            raise HTTPException(403, "Use an upload or a configured HTTPS document host.")
        for result in socket.getaddrinfo(target.host, 443):
            if not ipaddress.ip_address(result[4][0]).is_global:
                raise HTTPException(403, "Private addresses are disabled.")
        with httpx.stream("GET", target, timeout=15, follow_redirects=False,
                          trust_env=False, headers={"Accept-Encoding": "identity"}) as response:
            response.raise_for_status()
            data = bytearray()
            for block in response.iter_raw(65536):
                data.extend(block)
                if len(data) > config.LIMIT:
                    raise HTTPException(413, "Maximum file size is 5 MiB.")
            return bytes(data), target.path
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
        raise HTTPException(422, "Could not retrieve document.") from None


def sections(data, filename):
    if data.startswith(b"%PDF-"):
        pdf = PdfReader(BytesIO(data))
        if pdf.is_encrypted or len(pdf.pages) > 200:
            raise HTTPException(422, "Provide an unlocked PDF of up to 200 pages.")
        for i, page in enumerate(pdf.pages, 1):
            yield f"Page {i}", page.extract_text() or ""
    elif data.startswith(b"PK"):
        with ZipFile(BytesIO(data)) as archive:
            if sum(f.file_size for f in archive.infolist()) > 25 * 1024**2:
                raise HTTPException(413, "DOCX contents exceed 25 MiB.")
        for i, block in enumerate(Document(BytesIO(data)).iter_inner_content(), 1):
            if isinstance(block, Table):
                for j, row in enumerate(block.rows, 1):
                    yield f"Table block {i}, row {j}", " | ".join(c.text for c in row.cells)
            else:
                yield f"Block {i}", block.text
    elif filename.lower().endswith((".txt", ".html", ".htm")):
        text = data.decode("utf-8-sig")
        if not filename.lower().endswith(".txt"):
            parser = HTMLText()
            parser.feed(text)
            text = " ".join(parser.parts)
        yield "Text", text
    else:
        raise HTTPException(422, "Provide a PDF, DOCX, UTF-8 TXT or HTML document.")


def extract(data, filename):
    chunks = []
    try:
        for label, body in sections(data, filename):
            body = " ".join(body.split())
            for start in range(0, len(body), 850):
                chunks.append((f"{label} · {start // 850 + 1}", body[start:start + 1000]))
                if len(chunks) > 300:
                    raise HTTPException(413, "Document exceeds 300 passages. Split it first.")
                if start + 1000 >= len(body):
                    break
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Could not read this document.") from None
    if not chunks:
        raise HTTPException(422, "No text found. Run OCR on scanned pages first.")
    return chunks
