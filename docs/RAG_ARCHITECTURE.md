# InterviewLoop — RAG & Knowledge Retrieval Architecture

InterviewLoop's Retrieval-Augmented Generation (RAG) layer is implemented in [`backend/app/ai/rag/rag_service.py`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/backend/app/ai/rag/rag_service.py) (`LocalRAGRetriever`).

> **Important Technical Fact:** InterviewLoop currently uses **local paragraph-aware chunking and keyword-overlap scoring** stored in `reference_documents`. It does **not** use vector embeddings, a vector database (such as pgvector/Pinecone), or live external web search.

## 1. Ingestion & Chunking (`chunk_text`)

1. **Document Input**: Reference documents arrive either via synthetic demo seeding (`demo_seed.py`) or `LocalRAGRetriever.ingest_document(db, title, content, job_id, source_type)`.
2. **Paragraph-Aware Splitting**: `chunk_text(text, max_chars=450)` splits on blank lines (`\n\s*\n`). Paragraphs longer than `450` characters are split cleanly at word boundaries.
3. **Metadata & Storage**: Each chunk is stored as `{"chunk_index": int, "text": str}` inside `ReferenceDocument.chunks` (JSON column in `reference_documents`), alongside `doc_metadata={"job_id": job_id, "chunk_count": len(chunks)}`.

## 2. Retrieval & Scoring (`LocalRAGRetriever.search`)

1. **Query Tokenization**: Extracts lowercase alphanumeric tokens (`[a-zA-Z0-9_+#]+`) of length `>= 2`.
2. **Scope Filtering**: Queries `ReferenceDocument` rows where `job_id == target_job_id` or `job_id IS NULL` (global references).
3. **Overlap Scoring**: Computes `len(query_tokens.intersection(chunk_tokens))` per chunk and adds a `+1` relevance boost for job-scoped documents.
4. **Job Description Grounding**: When `job_id` is provided, the job's own `description` and `reference_material` are appended as grounded evidence.
5. **Top-K Selection**: Sorts by `relevance_score` descending and returns `top_k=4` chunks with `document_id`, `title`, `source_type`, `chunk_index`, `matched_terms`, and `text`.

## 3. Source Grounding in AI Responses

- `InterviewPreparationSkill` and `WorkplaceRecruiterAssistantWorkflow._run_research_preparation_workflow()` inject only retrieved chunks into Gemini's prompt (with `system_instruction="... Do not invent external sources."`).
- If no external sources exist, the generated guide cites only internal `ReferenceDocument` titles and job requirements.
