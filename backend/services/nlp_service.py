import logging
import os
import re
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from transformers import Pipeline, pipeline

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MODEL_NAME = os.getenv("SUMMARY_MODEL", "sshleifer/distilbart-cnn-12-6")
MAX_SUMMARY_CHARS = int(os.getenv("MAX_SUMMARY_CHARS", "2600"))

logger = logging.getLogger("research-summarizer.nlp")
_summarizer: Optional[Pipeline] = None


def get_summarizer() -> Pipeline:
    global _summarizer
    if _summarizer is None:
        logger.info("Loading Hugging Face summarization pipeline: %s", MODEL_NAME)
        _summarizer = pipeline(
            "summarization",
            model=MODEL_NAME,
            tokenizer=MODEL_NAME,
            device=-1,
        )
    return _summarizer


def chunk_text(text: str, max_chars: int = MAX_SUMMARY_CHARS) -> List[str]:
    paragraphs = [paragraph.strip() for paragraph in text.split("\n") if paragraph.strip()]
    chunks: List[str] = []
    current_chunk = ""

    for paragraph in paragraphs:
        if len(current_chunk) + len(paragraph) + 1 <= max_chars:
            current_chunk = f"{current_chunk}\n{paragraph}" if current_chunk else paragraph
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = paragraph

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def generate_summary(text: str) -> str:
    text = text.strip()
    if not text:
        return ""

    summarizer = get_summarizer()
    chunks = chunk_text(text)
    logger.info("Creating summary from %s chunk(s)", len(chunks))

    summaries = []
    for chunk in chunks:
        result = summarizer(
            chunk,
            max_length=160,
            min_length=60,
            do_sample=False,
            truncation=True,
        )
        summaries.append(result[0]["summary_text"].strip())

    if len(summaries) == 1:
        return summaries[0]

    combined = " ".join(summaries)
    final_result = summarizer(
        combined,
        max_length=180,
        min_length=80,
        do_sample=False,
        truncation=True,
    )
    return final_result[0]["summary_text"].strip()


def parse_findings(raw_text: str, max_findings: int = 5) -> List[str]:
    candidate_lines = [line.strip(" -•\t.") for line in re.split(r"[\r\n]+", raw_text) if line.strip()]
    if len(candidate_lines) <= 1:
        candidate_lines = [sentence.strip() for sentence in re.split(r"\.\s+", raw_text) if sentence.strip()]

    findings = []
    for line in candidate_lines:
        cleaned = re.sub(r"\s{2,}", " ", line).strip()
        if cleaned and len(cleaned) > 10:
            findings.append(cleaned)
        if len(findings) >= max_findings:
            break

    return findings[:max_findings] if findings else [raw_text.strip()]


def generate_key_findings(text: str, max_findings: int = 5) -> List[str]:
    text = text.strip()
    if not text:
        return []

    summary_text = generate_summary(text)
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", summary_text) if sentence.strip()]
    findings: List[str] = []

    for sentence in sentences:
        normalized = sentence.strip()
        if len(normalized) <= 20:
            continue
        if normalized.lower() in [item.lower() for item in findings]:
            continue
        findings.append(normalized)
        if len(findings) >= max_findings:
            break

    if findings:
        return findings
    return parse_findings(summary_text, max_findings=max_findings)


def extract_keywords(text: str, top_n: int = 10) -> List[str]:
    text = text.strip()
    if not text:
        return []

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=80)
    try:
        matrix = vectorizer.fit_transform([text])
        feature_names = vectorizer.get_feature_names_out()
        scores = matrix.toarray()[0]
        ranked = sorted(zip(feature_names, scores), key=lambda item: item[1], reverse=True)

        keywords: List[str] = []
        for term, score in ranked:
            normalized = term.lower().strip()
            if len(normalized) < 3:
                continue
            if not re.match(r"^[a-z0-9][a-z0-9\s\-]*[a-z0-9]$", normalized):
                continue
            if normalized not in keywords:
                keywords.append(normalized)
            if len(keywords) >= top_n:
                break

        return keywords
    except Exception as exc:
        logger.exception("Keyword extraction failed: %s", exc)
        return []
