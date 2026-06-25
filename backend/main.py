from fastapi import FastAPI, UploadFile, File  # type: ignore[import]
from fastapi.staticfiles import StaticFiles
import pdfplumber  # type: ignore[import]
from transformers import pipeline  # type: ignore[import]
import os
import re
from sklearn.feature_extraction.text import TfidfVectorizer # type: ignore[import]

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize the summarizer model
summarizer = pipeline(
    "summarization",
    model="facebook/bart-large-cnn"
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def extract_keywords_and_findings(text: str, num_keywords=5, num_findings=3):
    # Basic sentence splitting
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    
    if not sentences:
        return [], []

    # TF-IDF for Keywords
    vectorizer = TfidfVectorizer(stop_words='english', max_features=30)
    try:
        tfidf_matrix = vectorizer.fit_transform(sentences)
        
        # Sum tfidf scores across all sentences
        sum_tfidf = tfidf_matrix.sum(axis=0)
        
        # Get top keywords
        keywords_scores = [(word, sum_tfidf[0, idx]) for word, idx in vectorizer.vocabulary_.items()]
        keywords_scores = sorted(keywords_scores, key=lambda x: x[1], reverse=True)
        keywords = [word for word, score in keywords_scores[:num_keywords]]
        
        # Sentence scoring for Key Findings
        sentence_scores = []
        for i, sentence in enumerate(sentences):
            score = tfidf_matrix[i].sum()
            sentence_scores.append((score, sentence))
            
        sentence_scores = sorted(sentence_scores, key=lambda x: x[0], reverse=True)
        # Take top N
        key_findings = [s[1] for s in sentence_scores[:num_findings]]
        
    except Exception as e:
        # Fallback if TF-IDF fails (e.g. very little text)
        keywords = []
        key_findings = sentences[:num_findings]
        
    return keywords, key_findings

@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):

    filepath = os.path.join(
        UPLOAD_DIR,
        file.filename
    )

    with open(filepath, "wb") as buffer:
        buffer.write(await file.read())

    text = ""
    metadata = {}

    with pdfplumber.open(filepath) as pdf:
        metadata = pdf.metadata or {}
        
        for page in pdf.pages:
            # Crop top and bottom 10% to ignore headers and footers
            width = page.width
            height = page.height
            bbox = (0, height * 0.1, width, height * 0.9)
            cropped_page = page.within_bbox(bbox)
            
            page_text = cropped_page.extract_text()

            if page_text:
                text += page_text + "\n"

    # Extract Title and Author from metadata if available
    title = metadata.get('Title', file.filename)
    author = metadata.get('Author', 'Unknown')
    
    # decode if they are bytes
    if isinstance(title, bytes):
        try:
            title = title.decode('utf-8', 'ignore')
        except:
            title = file.filename
    if isinstance(author, bytes):
        try:
            author = author.decode('utf-8', 'ignore')
        except:
            author = 'Unknown'

    # Get keywords and key findings from the full extracted text
    keywords, key_findings = extract_keywords_and_findings(text)

    # For summarization, use the first 4000 characters to prevent memory issues with Bart
    short_text = text[:4000]

    if short_text.strip():
        # summarizer output format varies depending on transformers version, this handles the usual list of dicts
        summary_out = summarizer(
            short_text,
            max_length=200,
            min_length=50,
            do_sample=False
        )
        summary = summary_out[0]["summary_text"]
    else:
        summary = "No text could be extracted for summarization."

    return {
        "title": title,
        "author": author,
        "keywords": keywords,
        "summary": summary,
        "key_findings": key_findings
    }

# Mount the frontend directory to serve static files (HTML, CSS, JS)
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")