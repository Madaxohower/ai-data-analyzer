from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from collections import Counter
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

STORE_DIR = Path(__file__).resolve().parents[1] / "knowledge_store"
CHUNK_SIZE = 700
CHUNK_OVERLAP = 100
MAX_FILE_BYTES = 20 * 1024 * 1024
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def extract_document(filename: str, content: bytes) -> list[dict]:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported document type: {extension or '(none)'}")
    if not content:
        raise ValueError(f"{filename} is empty.")
    if len(content) > MAX_FILE_BYTES:
        raise ValueError(f"{filename} exceeds the 20 MB upload limit.")

    if extension == ".pdf":
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError

        try:
            document = PdfReader(BytesIO(content))
            pages = [
                {"text": (page.extract_text() or "").strip(), "page": number}
                for number, page in enumerate(document.pages, start=1)
            ]
        except PdfReadError as exc:
            raise ValueError(f"{filename} is not a readable PDF.") from exc
    elif extension == ".docx":
        from docx import Document
        from docx.opc.exceptions import PackageNotFoundError

        try:
            document = Document(BytesIO(content))
        except (BadZipFile, PackageNotFoundError) as exc:
            raise ValueError(f"{filename} is not a readable Word document.") from exc
        paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs]
        tables = [
            " | ".join(cell.text.strip() for cell in row.cells)
            for table in document.tables
            for row in table.rows
        ]
        text = "\n".join(part for part in paragraphs + tables if part)
        pages = [{"text": text, "page": 1}]
    else:
        try:
            text = content.decode("utf-8-sig").strip()
        except UnicodeDecodeError as exc:
            raise ValueError(f"{filename} must be a UTF-8 text file.") from exc
        pages = [{"text": text, "page": 1}]

    return [
        {"text": page["text"], "source": filename, "page": page["page"]}
        for page in pages
        if page["text"]
    ]


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk size must be positive and overlap must be smaller than size.")

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + size // 2, end)
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return chunks


def _token_counts(text: str) -> Counter[str]:
    return Counter(re.findall(r"[\w'-]{2,}", text.casefold()))


def _get_connection() -> sqlite3.Connection:
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(STORE_DIR / "knowledge.sqlite3")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS document_chunks (
            id TEXT PRIMARY KEY,
            text TEXT NOT NULL,
            source TEXT NOT NULL,
            page INTEGER NOT NULL,
            terms TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_document_chunks_source "
        "ON document_chunks(source)"
    )
    return connection


def index_documents(files: list[tuple[str, bytes]]) -> dict[str, int]:
    if not files:
        raise ValueError("Choose at least one document to index.")
    names = [name for name, _ in files]
    if len(names) != len(set(names)):
        raise ValueError("Each uploaded document must have a unique filename.")

    chunks_by_source: dict[str, list[dict]] = {}
    for filename, content in files:
        pages = extract_document(filename, content)
        chunks = []
        for page in pages:
            for text in chunk_text(page["text"]):
                terms = _token_counts(text)
                if not terms:
                    raise ValueError(f"{filename} contains a chunk with no searchable words.")
                chunk_id = hashlib.sha256(
                    f"{filename}\0{page['page']}\0{text}".encode("utf-8")
                ).hexdigest()
                chunks.append(
                    {
                        "id": chunk_id,
                        "text": text,
                        "source": filename,
                        "page": page["page"],
                        "terms": terms,
                    }
                )
        if not chunks:
            raise ValueError(f"No readable text found in {filename}.")
        chunks_by_source[filename] = chunks

    all_chunks = [chunk for chunks in chunks_by_source.values() for chunk in chunks]
    connection = _get_connection()
    try:
        with connection:
            for filename in chunks_by_source:
                connection.execute(
                    "DELETE FROM document_chunks WHERE source = ?",
                    (filename,),
                )
            connection.executemany(
                """
                INSERT INTO document_chunks (id, text, source, page, terms)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        chunk["id"],
                        chunk["text"],
                        chunk["source"],
                        chunk["page"],
                        json.dumps(chunk["terms"]),
                    )
                    for chunk in all_chunks
                ],
            )
    finally:
        connection.close()

    return {filename: len(chunks) for filename, chunks in chunks_by_source.items()}


def retrieve_documents(query: str, top_k: int = 4) -> list[dict]:
    if not query.strip():
        raise ValueError("Enter a question to search your documents.")
    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    query_terms = _token_counts(query)
    if not query_terms:
        raise ValueError("Question must include at least one searchable word.")

    connection = _get_connection()
    try:
        rows = connection.execute(
            "SELECT text, source, page, terms FROM document_chunks"
        ).fetchall()
    finally:
        connection.close()
    if not rows:
        return []

    document_terms = [json.loads(row[3]) for row in rows]
    document_frequency = Counter(
        term
        for terms in document_terms
        for term in terms
    )
    document_count = len(document_terms)
    inverse_frequency = {
        term: math.log((document_count + 1) / (frequency + 1)) + 1
        for term, frequency in document_frequency.items()
    }

    def weighted_vector(terms: dict[str, int]) -> dict[str, float]:
        return {
            term: (1 + math.log(count)) * inverse_frequency[term]
            for term, count in terms.items()
            if term in inverse_frequency
        }

    query_vector = weighted_vector(query_terms)
    query_norm = math.sqrt(sum(value * value for value in query_vector.values()))
    matches = []
    for (text, source, page, _), terms in zip(rows, document_terms):
        vector = weighted_vector(terms)
        vector_norm = math.sqrt(sum(value * value for value in vector.values()))
        denominator = query_norm * vector_norm
        similarity = (
            sum(
                weight * vector.get(term, 0.0)
                for term, weight in query_vector.items()
            )
            / denominator
            if denominator
            else 0.0
        )
        if similarity <= 0.0:
            continue
        matches.append(
            {
                "text": text,
                "source": source,
                "page": page,
                "score": round(1.0 - similarity, 4),
            }
        )
    return sorted(matches, key=lambda match: match["score"])[:top_k]


def list_indexed_documents() -> list[str]:
    connection = _get_connection()
    try:
        rows = connection.execute(
            "SELECT DISTINCT source FROM document_chunks ORDER BY source"
        ).fetchall()
    finally:
        connection.close()
    return [row[0] for row in rows]
