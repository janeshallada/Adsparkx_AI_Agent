"""
rag_pipeline.py — Retrieval-Augmented Generation (RAG) Pipeline.

This module implements the complete RAG pipeline:
  1. Document Ingestion  — Reads .txt, .md, and .pdf files from /data
  2. Strategic Chunking  — RecursiveCharacterTextSplitter for context-preserving chunks
  3. Vector Embeddings   — Gemini text-embedding-004 (768-dimensional dense vectors)
  4. ChromaDB Storage    — Persistent local vector store with metadata
  5. Semantic Retrieval  — Cosine similarity search returning top-k relevant chunks

Mathematical Foundation:
  Similarity(Q, D) = (Q · D) / (||Q|| * ||D||)

  Where Q is the query embedding vector and D is a document chunk embedding vector.
  ChromaDB uses cosine distance (1 - cosine_similarity), so scores are converted
  back to similarity by: score = 1.0 - distance.
"""

import os
import logging
from pathlib import Path
from typing import Optional

from langchain_text_splitters import RecursiveCharacterTextSplitter
from google import genai
import chromadb

from src.config import (
    GEMINI_API_KEY,
    GEMINI_EMBEDDING_MODEL,
    CHROMA_DB_DIR,
    CHROMA_COLLECTION_NAME,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    TOP_K_RESULTS,
    DATA_DIR,
)

logger = logging.getLogger(__name__)


class LocalRAGPipeline:
    """
    End-to-end RAG pipeline for loading, indexing, and querying
    the customer support knowledge base.
    """

    def __init__(self, db_dir: str = CHROMA_DB_DIR):
        """
        Initializes the Gemini client and persistent ChromaDB collection.

        Args:
            db_dir: Directory path for ChromaDB persistence. Using a persistent
                    store prevents re-indexing documents on every application restart.
        """
        self.gemini_client = genai.Client(api_key=GEMINI_API_KEY)

        # Persistent ChromaDB client — data survives application restarts
        self.chroma_client = chromadb.PersistentClient(path=db_dir)
        self.collection = self.chroma_client.get_or_create_collection(
            name=CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},  # Ensure cosine distance metric
        )

        # Text splitter: tries paragraph → sentence → word → char splits in order
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

        logger.info(
            f"[RAG Pipeline] Initialized. DB: {db_dir} | "
            f"Collection: {CHROMA_COLLECTION_NAME} | "
            f"Chunk size: {CHUNK_SIZE} | Overlap: {CHUNK_OVERLAP}"
        )

    # ──────────────────────────────────────────────────────────────────────────
    # Embedding Generation
    # ──────────────────────────────────────────────────────────────────────────

    def get_embedding(self, text: str) -> list[float]:
        """
        Converts text into a 768-dimensional dense vector embedding using
        Gemini's text-embedding-004 model.

        Two semantically similar texts produce vectors that are geometrically
        close in the 768-dimensional embedding space, enabling semantic search
        without requiring exact keyword matches.

        Args:
            text: Raw text string to embed.

        Returns:
            A list of 768 floating-point numbers representing the semantic
            meaning of the input text.
        """
        response = self.gemini_client.models.embed_content(
            model=GEMINI_EMBEDDING_MODEL,
            contents=text,
        )
        return response.embeddings[0].values

    # ──────────────────────────────────────────────────────────────────────────
    # Document Ingestion
    # ──────────────────────────────────────────────────────────────────────────

    def _read_document(self, file_path: Path) -> Optional[str]:
        """
        Reads and extracts raw text from .txt, .md, and .pdf files.

        Args:
            file_path: Path object pointing to the document file.

        Returns:
            Extracted text string, or None if the file cannot be read.
        """
        suffix = file_path.suffix.lower()

        if suffix in (".txt", ".md"):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as exc:
                logger.error(f"[RAG] Failed to read {file_path.name}: {exc}")
                return None

        elif suffix == ".pdf":
            try:
                from pypdf import PdfReader
                reader = PdfReader(str(file_path))
                pages_text = []
                for page_num, page in enumerate(reader.pages, 1):
                    extracted = page.extract_text()
                    if extracted:
                        pages_text.append(f"[Page {page_num}]\n{extracted}")
                return "\n\n".join(pages_text) if pages_text else None
            except Exception as exc:
                logger.error(f"[RAG] Failed to parse PDF {file_path.name}: {exc}")
                return None

        elif suffix in (".docx",):
            try:
                import docx
                doc = docx.Document(str(file_path))
                return "\n".join([para.text for para in doc.paragraphs])
            except Exception as exc:
                logger.error(f"[RAG] Failed to read DOCX {file_path.name}: {exc}")
                return None

        else:
            logger.warning(f"[RAG] Unsupported file type: {suffix} ({file_path.name})")
            return None

    def ingest_document(self, file_path: Path) -> int:
        """
        Parses a document, splits it into overlapping chunks, generates
        embeddings for each chunk, and stores them in ChromaDB.

        Args:
            file_path: Path to the document file to ingest.

        Returns:
            The number of chunks successfully added to the vector store.
        """
        doc_name = file_path.name
        logger.info(f"[RAG] Ingesting: {doc_name}")

        raw_text = self._read_document(file_path)
        if not raw_text or not raw_text.strip():
            logger.warning(f"[RAG] No text extracted from {doc_name}. Skipping.")
            return 0

        # Strategic Chunking — RecursiveCharacterTextSplitter preserves
        # paragraph and sentence boundaries wherever possible
        chunks = self.text_splitter.split_text(raw_text)
        logger.info(f"[RAG] {doc_name}: {len(chunks)} chunks generated.")

        added_count = 0
        for idx, chunk in enumerate(chunks):
            if not chunk.strip():
                continue

            try:
                embedding = self.get_embedding(chunk)
                chunk_id = f"{doc_name}_chunk_{idx}"

                # Determine page/section metadata
                page_ref = "unknown"
                if "[Page " in chunk:
                    import re
                    match = re.search(r"\[Page (\d+)\]", chunk)
                    if match:
                        page_ref = f"page_{match.group(1)}"
                else:
                    page_ref = f"section_{idx}"

                self.collection.add(
                    ids=[chunk_id],
                    embeddings=[embedding],
                    metadatas=[{
                        "source": doc_name,
                        "chunk_index": idx,
                        "page_or_section": page_ref,
                        "char_count": len(chunk),
                    }],
                    documents=[chunk],
                )
                added_count += 1

            except Exception as exc:
                logger.error(f"[RAG] Failed to embed/store chunk {idx} of {doc_name}: {exc}")

        logger.info(f"[RAG] {doc_name}: {added_count}/{len(chunks)} chunks indexed.")
        return added_count

    def ingest_all_documents(self, data_dir: str = DATA_DIR) -> dict:
        """
        Scans the /data directory and ingests all supported documents.
        Skips documents that are already indexed (by checking chunk ID existence).

        Args:
            data_dir: Directory path containing knowledge base documents.

        Returns:
            A summary dict mapping filename → chunk count.
        """
        data_path = Path(data_dir)
        if not data_path.exists():
            logger.error(f"[RAG] Data directory not found: {data_dir}")
            return {}

        supported_extensions = {".txt", ".md", ".pdf", ".docx"}
        files = [
            f for f in data_path.iterdir()
            if f.is_file() and f.suffix.lower() in supported_extensions
        ]

        if not files:
            logger.warning(f"[RAG] No supported documents found in {data_dir}")
            return {}

        summary = {}
        for file_path in sorted(files):
            # Skip if already indexed (check for first chunk ID)
            test_id = f"{file_path.name}_chunk_0"
            try:
                existing = self.collection.get(ids=[test_id])
                if existing and existing["ids"]:
                    logger.info(f"[RAG] {file_path.name}: already indexed, skipping.")
                    # Count existing chunks for this document
                    all_results = self.collection.get(
                        where={"source": file_path.name}
                    )
                    summary[file_path.name] = len(all_results["ids"])
                    continue
            except Exception:
                pass  # Not found, proceed with ingestion

            count = self.ingest_document(file_path)
            summary[file_path.name] = count

        total_chunks = sum(summary.values())
        logger.info(
            f"[RAG] Ingestion complete. "
            f"{len(summary)} documents | {total_chunks} total chunks."
        )
        return summary

    def get_total_chunk_count(self) -> int:
        """Returns the total number of chunks currently in the vector store."""
        return self.collection.count()

    # ──────────────────────────────────────────────────────────────────────────
    # Semantic Retrieval
    # ──────────────────────────────────────────────────────────────────────────

    def retrieve_context(self, query: str, top_k: int = TOP_K_RESULTS) -> list[dict]:
        """
        Performs a semantic similarity search against the vector database.

        Process:
          1. Embed the user query using the same text-embedding-004 model.
          2. Calculate cosine similarity between the query vector and all
             indexed document chunk vectors.
          3. Return the top-k chunks with highest similarity scores.

        Cosine Similarity Formula:
          Similarity(Q, D) = (Q · D) / (||Q|| × ||D||)

        ChromaDB internally returns cosine distance (1 - similarity), which is
        converted back to a [0, 1] similarity score here.

        Args:
            query: The user's support question.
            top_k: Number of most relevant chunks to retrieve.

        Returns:
            A list of dicts, each containing:
              - text: The chunk text content
              - source: Source document filename
              - page_or_section: Page number or section identifier
              - score: Cosine similarity score [0.0, 1.0]
        """
        if self.collection.count() == 0:
            logger.warning("[RAG] Vector store is empty. Run ingest_all_documents() first.")
            return []

        try:
            query_embedding = self.get_embedding(query)

            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, self.collection.count()),
                include=["documents", "metadatas", "distances"],
            )

            retrieved_items = []
            if results and results.get("documents") and results["documents"][0]:
                docs = results["documents"][0]
                metas = results["metadatas"][0]
                distances = results.get("distances", [[]])[0]

                for i in range(len(docs)):
                    # Convert cosine distance → cosine similarity
                    distance = distances[i] if i < len(distances) else 1.0
                    similarity_score = max(0.0, 1.0 - distance)

                    retrieved_items.append({
                        "text": docs[i],
                        "source": metas[i].get("source", "unknown"),
                        "page_or_section": metas[i].get("page_or_section", "unknown"),
                        "score": round(similarity_score, 4),
                    })

            # Sort by score descending (highest relevance first)
            retrieved_items.sort(key=lambda x: x["score"], reverse=True)

            if retrieved_items:
                logger.info(
                    f"[RAG] Retrieved {len(retrieved_items)} chunks for query. "
                    f"Best score: {retrieved_items[0]['score']:.4f} "
                    f"(Source: {retrieved_items[0]['source']})"
                )

            return retrieved_items

        except Exception as exc:
            logger.error(f"[RAG] Retrieval error: {exc}")
            return []

    def reset_collection(self) -> None:
        """
        Deletes and recreates the ChromaDB collection.
        Use this to force a full re-indexing of all documents.
        """
        logger.warning("[RAG] Resetting ChromaDB collection — all indexed data will be deleted.")
        self.chroma_client.delete_collection(CHROMA_COLLECTION_NAME)
        self.collection = self.chroma_client.get_or_create_collection(
            name=CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("[RAG] Collection reset complete.")


# ──────────────────────────────────────────────────────────────────────────────
# Standalone Test
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    pipeline = LocalRAGPipeline()

    print("\n[1] Ingesting documents...")
    summary = pipeline.ingest_all_documents()
    print(f"    Ingestion summary: {summary}")
    print(f"    Total chunks in DB: {pipeline.get_total_chunk_count()}")

    queries = [
        "How do I reset my password?",
        "What is the API bearer token format?",
        "How are billing disputes handled?",
        "My browser cache needs to be cleared",
        "What is the uptime SLA for Enterprise plans?",
    ]

    print("\n[2] Running retrieval tests...")
    for query in queries:
        print(f"\n  Query: {query}")
        results = pipeline.retrieve_context(query, top_k=2)
        for r in results:
            print(f"    Score: {r['score']:.4f} | Source: {r['source']} | "
                  f"Section: {r['page_or_section']}")
            print(f"    Preview: {r['text'][:100]}...")
