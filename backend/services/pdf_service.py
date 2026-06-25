import logging
import os
import re
from pathlib import Path
from typing import Tuple

import pdfplumber
from dotenv import load_dotenv
from fastapi import HTTPException, UploadFile
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_415_UNSUPPORTED_MEDIA_TYPE

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

UPLOAD_DIR = BASE_DIR / os.getenv("UPLOAD_DIR", "uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
FILE_SIZE_LIMIT_BYTES = int(os.getenv("MAX_FILE_SIZE_MB", "20")) * 1024 * 1024

logger = logging.getLogger("research-summarizer.pdf")

ALLOWED_EXTENSIONS = {".pdf"}
ALLOWED_MIME_TYPES = {"application/pdf"}


def sanitize_filename(filename: str) -> str:
    safe_name = os.path.basename(filename)
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", safe_name)
    return safe_name


def validate_pdf_upload(file: UploadFile) -> None:
    filename = file.filename or ""
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_EXTENSIONS or file.content_type not in ALLOWED_MIME_TYPES:
        logger.warning("Unsupported upload attempt: %s (%s)", filename, file.content_type)
        raise HTTPException(
            status_code=HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Please upload a valid PDF file.",
        )


def save_upload_file(filename: str, file_bytes: bytes) -> str:
    safe_name = sanitize_filename(filename)
    destination = UPLOAD_DIR / safe_name
    counter = 1
    while destination.exists():
        destination = UPLOAD_DIR / f"{destination.stem}_{counter}{destination.suffix}"
        counter += 1

    logger.info("Saving uploaded file to %s", destination)
    destination.write_bytes(file_bytes)
    return str(destination)


def extract_text_and_title(filepath: str) -> Tuple[str, str, int]:
    with pdfplumber.open(filepath) as pdf:
        pages = pdf.pages
        page_count = len(pages)
        text_fragments = []
        for page in pages:
            page_text = page.extract_text()
            if page_text:
                text_fragments.append(page_text)

        full_text = "\n".join(text_fragments).strip()
        title = extract_title(pdf, full_text)

    return full_text, title, page_count


def extract_title(pdf: pdfplumber.PDF, full_text: str) -> str:
    metadata_title = None
    try:
        metadata_title = pdf.metadata.get("Title") if pdf.metadata else None
    except Exception:
        metadata_title = None

    if metadata_title and len(metadata_title.strip()) > 5:
        return metadata_title.strip()

    if pdf.pages:
        first_page_text = pdf.pages[0].extract_text() or ""
        candidate_lines = [line.strip() for line in first_page_text.splitlines() if line.strip()]
        for line in candidate_lines[:6]:
            if 8 < len(line) < 140 and len(line.split()) > 3:
                if not line.lower().startswith(("abstract", "introduction", "keywords", "references")):
                    return line

    fallback_lines = [line.strip() for line in full_text.splitlines() if line.strip()]
    if fallback_lines:
        return fallback_lines[0]

    return "Untitled Paper"
