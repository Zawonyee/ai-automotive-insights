"""Document ingestion pipeline for uploaded competitor-analysis materials."""

from __future__ import annotations

import csv
import hashlib
import re
from datetime import UTC, datetime
from io import BytesIO, StringIO
from pathlib import Path
from uuid import uuid4

from docx import Document
from fastapi import UploadFile
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models import KnowledgeChunk, KnowledgeDocument
from api.schemas import DocumentChunk, UploadSummary
from api.vector_index import rebuild_project_vector_index

UPLOAD_DIR = Path("data/uploads")
KNOWLEDGE_DIR = Path("data/knowledge_base")
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
CHUNK_SIZE = 900
CHUNK_OVERLAP = 120


async def ingest_upload_file(
    file: UploadFile,
    project_id: str | None = None,
    db: Session | None = None,
) -> UploadSummary:
    """Store, parse, clean, and chunk a single uploaded file."""
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(f"{file.filename} exceeds 20MB upload limit")

    original_name = _safe_filename(file.filename or "unnamed")
    stored_path = _store_upload(original_name, content, project_id=project_id)
    source_hash = compute_source_hash(content)
    if db is not None and project_id is not None:
        duplicate = find_existing_document_by_hash(db=db, project_id=project_id, source_hash=source_hash)
        if duplicate is not None:
            return _duplicate_upload_summary(
                filename=original_name,
                content_type=file.content_type or "application/octet-stream",
                size_bytes=len(content),
                stored_path=stored_path,
                duplicate=duplicate,
            )

    text, parser = parse_document(original_name, content)
    cleaned_text = clean_text(text)
    chunks = chunk_text(cleaned_text)
    chunk_records = _write_chunks(
        original_name,
        stored_path,
        parser,
        chunks,
        project_id=project_id,
    )
    status = "parsed" if chunk_records else "unsupported"
    if db is not None and project_id is not None:
        _persist_chunks(
            db=db,
            records=chunk_records,
            filename=original_name,
            content_type=file.content_type or "application/octet-stream",
            parser=parser,
            status=status,
            source_path=stored_path,
            size_bytes=len(content),
            text_chars=len(cleaned_text),
            project_id=project_id,
            source_hash=source_hash,
        )

    return UploadSummary(
        filename=original_name,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
        status=status,
        parser=parser,
        text_chars=len(cleaned_text),
        chunks_count=len(chunk_records),
        stored_path=str(stored_path.as_posix()),
    )


def parse_document(filename: str, content: bytes) -> tuple[str, str]:
    """Extract text from supported document formats."""
    suffix = Path(filename).suffix.lower()
    if suffix in {".txt", ".md"}:
        return _decode_text(content), "plain_text"
    if suffix == ".csv":
        return _parse_csv(content), "csv"
    if suffix == ".pdf":
        return _parse_pdf(content), "pypdf"
    if suffix == ".docx":
        return _parse_docx(content), "python-docx"
    if suffix == ".xlsx":
        return _parse_xlsx(content), "openpyxl"
    return "", "unsupported"


def clean_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph boundaries."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks for later embedding."""
    if not text:
        return []
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap")

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - overlap
    return [chunk for chunk in chunks if chunk]


def store_upload_content(filename: str, content: bytes, project_id: str | None = None) -> tuple[str, Path]:
    """Store raw upload bytes without parsing them yet."""
    original_name = _safe_filename(filename or "unnamed")
    return original_name, _store_upload(original_name, content, project_id=project_id)


def compute_source_hash(content: bytes) -> str:
    """Return a stable content hash used as the ingestion idempotency key."""
    return hashlib.sha256(content).hexdigest()


def find_existing_document_by_hash(
    *,
    db: Session,
    project_id: str,
    source_hash: str,
) -> KnowledgeDocument | None:
    """Find an already-ingested source document by project-scoped content hash."""
    return db.scalar(
        select(KnowledgeDocument).where(
            KnowledgeDocument.project_id == project_id,
            KnowledgeDocument.source_hash == source_hash,
        )
    )


def list_recent_chunks(
    limit: int = 20,
    project_id: str | None = None,
    db: Session | None = None,
) -> list[DocumentChunk]:
    """Read recent chunks from the database or local JSONL fallback."""
    if db is not None and project_id is not None:
        records = db.scalars(
            select(KnowledgeChunk)
            .where(KnowledgeChunk.project_id == project_id)
            .order_by(KnowledgeChunk.created_at.desc(), KnowledgeChunk.chunk_index.asc())
            .limit(limit)
        ).all()
        return [_chunk_from_record(record) for record in records]

    knowledge_dir = _project_dir(KNOWLEDGE_DIR, project_id)
    if not knowledge_dir.exists():
        return []

    records: list[DocumentChunk] = []
    chunk_files = sorted(
        knowledge_dir.glob("*.jsonl"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for path in chunk_files:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            records.append(DocumentChunk.model_validate_json(line))
            if len(records) >= limit:
                return records
    return records


def _persist_chunks(
    db: Session,
    records: list[DocumentChunk],
    filename: str,
    content_type: str,
    parser: str,
    status: str,
    source_path: Path,
    size_bytes: int,
    text_chars: int,
    project_id: str,
    source_hash: str | None = None,
) -> None:
    if not records:
        return

    document = KnowledgeDocument(
        id=records[0].document_id,
        project_id=project_id,
        filename=filename,
        content_type=content_type,
        parser=parser,
        status=status,
        source_path=str(source_path.as_posix()),
        source_hash=source_hash,
        size_bytes=size_bytes,
        text_chars=text_chars,
        chunks_count=len(records),
    )
    db.add(document)
    db.add_all(
        KnowledgeChunk(
            id=record.id,
            document_id=record.document_id,
            project_id=project_id,
            chunk_index=record.chunk_index,
            text=record.text,
        )
        for record in records
    )
    db.commit()
    rebuild_project_vector_index(project_id=project_id, db=db)


def _chunk_from_record(record: KnowledgeChunk) -> DocumentChunk:
    document = record.document
    return DocumentChunk(
        id=record.id,
        document_id=record.document_id,
        project_id=record.project_id,
        filename=document.filename,
        chunk_index=record.chunk_index,
        text=record.text,
        parser=document.parser,
        source_path=document.source_path,
        created_at=record.created_at.isoformat(),
    )


def _store_upload(filename: str, content: bytes, project_id: str | None = None) -> Path:
    upload_dir = _project_dir(UPLOAD_DIR, project_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_path = upload_dir / f"{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}_{uuid4().hex}_{filename}"
    stored_path.write_bytes(content)
    return stored_path


def _write_chunks(
    filename: str,
    stored_path: Path,
    parser: str,
    chunks: list[str],
    project_id: str | None = None,
    document_id: str | None = None,
) -> list[DocumentChunk]:
    if not chunks:
        return []

    knowledge_dir = _project_dir(KNOWLEDGE_DIR, project_id)
    knowledge_dir.mkdir(parents=True, exist_ok=True)
    document_id = document_id or uuid4().hex
    created_at = datetime.now(UTC).isoformat()
    records = [
        DocumentChunk(
            id=f"{document_id}-{index}",
            document_id=document_id,
            project_id=project_id,
            filename=filename,
            chunk_index=index,
            text=chunk,
            parser=parser,
            source_path=str(stored_path.as_posix()),
            created_at=created_at,
        )
        for index, chunk in enumerate(chunks)
    ]

    jsonl_path = knowledge_dir / f"{document_id}.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(record.model_dump_json() + "\n")
    return records


def _project_dir(base_dir: Path, project_id: str | None) -> Path:
    if project_id is None:
        return base_dir
    return base_dir / _safe_filename(project_id)


def _safe_filename(filename: str) -> str:
    name = Path(filename).name.strip() or "unnamed"
    return re.sub(r"[^A-Za-z0-9._\-\u4e00-\u9fff]+", "_", name)


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore")


def _parse_csv(content: bytes) -> str:
    text = _decode_text(content)
    reader = csv.reader(StringIO(text))
    return "\n".join(" | ".join(cell.strip() for cell in row) for row in reader)


def _parse_pdf(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def _parse_docx(content: bytes) -> str:
    document = Document(BytesIO(content))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    table_rows = []
    for table in document.tables:
        for row in table.rows:
            table_rows.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join([*paragraphs, *table_rows])


def _parse_xlsx(content: bytes) -> str:
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    lines: list[str] = []
    for worksheet in workbook.worksheets:
        lines.append(f"# {worksheet.title}")
        for row in worksheet.iter_rows(values_only=True):
            values = ["" if value is None else str(value).strip() for value in row]
            if any(values):
                lines.append(" | ".join(values))
    workbook.close()
    return "\n".join(lines)


def ingest_stored_file(
    *,
    filename: str,
    content_type: str,
    stored_path: Path,
    project_id: str,
    db: Session,
) -> UploadSummary:
    """Parse a file that was already stored by an async upload request."""
    content = stored_path.read_bytes()
    source_hash = compute_source_hash(content)
    duplicate = find_existing_document_by_hash(db=db, project_id=project_id, source_hash=source_hash)
    if duplicate is not None:
        return _duplicate_upload_summary(
            filename=filename,
            content_type=content_type,
            size_bytes=len(content),
            stored_path=stored_path,
            duplicate=duplicate,
        )

    text, parser = parse_document(filename, content)
    cleaned_text = clean_text(text)
    chunks = chunk_text(cleaned_text)
    chunk_records = _write_chunks(
        filename,
        stored_path,
        parser,
        chunks,
        project_id=project_id,
    )
    status = "parsed" if chunk_records else "unsupported"
    _persist_chunks(
        db=db,
        records=chunk_records,
        filename=filename,
        content_type=content_type,
        parser=parser,
        status=status,
        source_path=stored_path,
        size_bytes=len(content),
        text_chars=len(cleaned_text),
        project_id=project_id,
        source_hash=source_hash,
    )
    return UploadSummary(
        filename=filename,
        content_type=content_type,
        size_bytes=len(content),
        status=status,
        parser=parser,
        text_chars=len(cleaned_text),
        chunks_count=len(chunk_records),
        stored_path=str(stored_path.as_posix()),
    )


def _duplicate_upload_summary(
    *,
    filename: str,
    content_type: str,
    size_bytes: int,
    stored_path: Path,
    duplicate: KnowledgeDocument,
) -> UploadSummary:
    return UploadSummary(
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        status="parsed",
        parser=duplicate.parser,
        text_chars=duplicate.text_chars,
        chunks_count=duplicate.chunks_count,
        stored_path=str(stored_path.as_posix()),
        duplicate_of_document_id=duplicate.id,
    )
