import logging
import os

from fastapi import APIRouter, HTTPException, UploadFile, File
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_413_REQUEST_ENTITY_TOO_LARGE

from models.schemas import UploadResponse
from services.pdf_service import (
    FILE_SIZE_LIMIT_BYTES,
    extract_text_and_title,
    save_upload_file,
    validate_pdf_upload,
)
from services.nlp_service import (
    extract_keywords,
    generate_key_findings,
    generate_summary,
)

router = APIRouter()
logger = logging.getLogger("research-summarizer.upload")

@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    logger.info("Received upload request for file: %s", file.filename)
    validate_pdf_upload(file)

    file_bytes = await file.read()
    if len(file_bytes) > FILE_SIZE_LIMIT_BYTES:
        logger.warning(
            "Rejected file %s: size %s exceeds limit",
            file.filename,
            len(file_bytes),
        )
        raise HTTPException(
            status_code=HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File must be smaller than {FILE_SIZE_LIMIT_BYTES // (1024 * 1024)} MB.",
        )

    file_path = save_upload_file(file.filename, file_bytes)
    text, title, page_count = extract_text_and_title(file_path)

    if not text.strip():
        logger.error("No extractable text found in %s", file_path)
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF did not contain extractable text.",
        )

    keywords = extract_keywords(text)
    summary = generate_summary(text)
    key_findings = generate_key_findings(text)

    return UploadResponse(
        title=title,
        keywords=keywords,
        summary=summary,
        key_findings=key_findings,
        page_count=page_count,
        file_name=os.path.basename(file_path),
    )
