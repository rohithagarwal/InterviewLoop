import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.entities import Job, ReferenceDocument


def chunk_text(text: str, max_chars: int = 450) -> List[Dict[str, Any]]:
    """Splits document text into paragraph-aware chunks with index metadata."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: List[Dict[str, Any]] = []
    for para in paragraphs:
        if len(para) <= max_chars:
            chunks.append({"chunk_index": len(chunks), "text": para})
        else:
            words = para.split()
            buf: List[str] = []
            cur_len = 0
            for w in words:
                if cur_len + len(w) + 1 > max_chars and buf:
                    chunks.append({"chunk_index": len(chunks), "text": " ".join(buf)})
                    buf = [w]
                    cur_len = len(w)
                else:
                    buf.append(w)
                    cur_len += len(w) + 1
            if buf:
                chunks.append({"chunk_index": len(chunks), "text": " ".join(buf)})
    return chunks


class LocalRAGRetriever:
    """Local keyword & overlap document retriever with an extensible interface for future vector embeddings."""

    def ingest_document(
        self,
        db: Session,
        title: str,
        content: str,
        job_id: Optional[int] = None,
        source_type: str = "uploaded_document",
    ) -> ReferenceDocument:
        chunks = chunk_text(content)
        doc = ReferenceDocument(
            job_id=job_id,
            title=title,
            source_type=source_type,
            content=content,
            chunks=chunks,
            doc_metadata={"job_id": job_id, "chunk_count": len(chunks)},
            is_synthetic=False,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc

    def search(
        self,
        db: Session,
        query: str,
        job_id: Optional[int] = None,
        top_k: int = 4,
    ) -> List[Dict[str, Any]]:
        tokens = {t for t in re.findall(r"[a-zA-Z0-9_+#]+", query.lower()) if len(t) >= 2}
        q = db.query(ReferenceDocument)
        if job_id is not None:
            docs = q.filter((ReferenceDocument.job_id == job_id) | (ReferenceDocument.job_id.is_(None))).all()
        else:
            docs = q.all()

        scored: List[Dict[str, Any]] = []
        for doc in docs:
            for ch in (doc.chunks or []):
                ch_text = ch.get("text", "")
                ch_tokens = set(re.findall(r"[a-zA-Z0-9_+#]+", ch_text.lower()))
                overlap = tokens.intersection(ch_tokens)
                score = len(overlap)
                if doc.job_id == job_id and job_id is not None:
                    score += 1  # slight boost for job-scoped reference material
                if score > 0 or not tokens:
                    scored.append(
                        {
                            "document_id": doc.id,
                            "title": doc.title,
                            "source_type": doc.source_type,
                            "chunk_index": ch.get("chunk_index", 0),
                            "text": ch_text,
                            "matched_terms": sorted(overlap),
                            "relevance_score": score,
                        }
                    )

        # Also include job's own description & reference_material as grounded evidence if job_id is given
        if job_id is not None:
            job = db.query(Job).filter(Job.id == job_id).first()
            if job:
                scored.append(
                    {
                        "document_id": f"job-{job.id}",
                        "title": f"{job.title} — Job Description",
                        "source_type": "job_description",
                        "chunk_index": 0,
                        "text": job.description,
                        "matched_terms": sorted(tokens.intersection(set(re.findall(r"[a-zA-Z0-9_+#]+", job.description.lower())))),
                        "relevance_score": 2,
                    }
                )

        scored.sort(key=lambda x: x["relevance_score"], reverse=True)
        return scored[:top_k]


rag_retriever = LocalRAGRetriever()
