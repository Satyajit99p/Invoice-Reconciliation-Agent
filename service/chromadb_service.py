from pathlib import Path
from typing import List
from sentence_transformers import SentenceTransformer
from nltk.tokenize import sent_tokenize

from data.chromadb_da import ChromaDB


class RagHelper:
    def __init__(self):
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def chunk_text(self,text: str, 
        chunk_size: int, 
        chunk_overlap: int) -> List[str]:
        sentences = sent_tokenize(text)
        
        chunks = []
        current_chunk = []
        current_len = 0

        for sent in sentences:
            words = sent.split()
            if current_len + len(words) > chunk_size:
                chunks.append(" ".join(current_chunk))

                # overlap
                overlap_words = current_chunk[-chunk_overlap:] if chunk_overlap > 0 else []
                current_chunk = overlap_words + words
                current_len = len(current_chunk)
            else:
                current_chunk.extend(words)
                current_len += len(words)

        if current_chunk:
            chunks.append(" ".join(current_chunk))

        return chunks

    def save_vector_embeddings(
        self,
        file_path,
        collection_name,
        chunk_size=80,
        chunk_overlap=20,
        base_metadata=None,
    ):
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(file_path)

        chunks = self.chunk_text(
            path.read_text(encoding="utf-8", errors="ignore"),
            chunk_size,
            chunk_overlap
        )
        if not chunks:
            return 0

        embeddings = self.model.encode(
            chunks,
            batch_size=32,
            show_progress_bar=False,
            normalize_embeddings=True  # good for cosine similarity
        )

        base = base_metadata or {}
        metadatas = [
            {
                "source_file": path.name,
                "source_path": str(path),
                "chunk_index": i,
                "chunk_length": len(chunk),
                **base,
            }
            for i, chunk in enumerate(chunks)
        ]

        ids = [f"{path.stem}-{i}" for i in range(len(chunks))]

        ChromaDB.add_embeddings(
            collection_name,
            embeddings,
            metadatas,
            documents=chunks,
            ids=ids,
        )

        return len(chunks)

    def save_text_embeddings(
        self,
        text_content: str,
        source_name: str,
        collection_name: str,
        chunk_size: int = 80,
        chunk_overlap: int = 20,
        base_metadata: dict = None,
    ):
        """Save embeddings from direct text content instead of file path."""
        if not text_content.strip():
            return 0

        chunks = self.chunk_text(text_content, chunk_size, chunk_overlap)
        if not chunks:
            return 0

        embeddings = self.model.encode(
            chunks,
            batch_size=32,
            show_progress_bar=False,
            normalize_embeddings=True
        )

        base = base_metadata or {}
        metadatas = [
            {
                "source_file": source_name,
                "chunk_index": i,
                "chunk_length": len(chunk),
                "document_type": "uploaded_document",
                **base,
            }
            for i, chunk in enumerate(chunks)
        ]

        # Create unique IDs based on source name and chunk index
        import uuid
        unique_id = str(uuid.uuid4())[:8]
        ids = [f"{source_name}-{unique_id}-{i}" for i in range(len(chunks))]

        chromadb_service = ChromaDB()

        chromadb_service.add_embeddings(
            collection_name,
            embeddings,
            metadatas,
            documents=chunks,
            ids=ids,
        )

        return len(chunks)

    def batch_process_documents(
        self,
        documents: List[dict],
        collection_name: str,
        chunk_size: int = 80,
        chunk_overlap: int = 20,
    ):
        """
        Process multiple documents in batch.
        documents: List of dicts with keys: 'text', 'filename', 'file_type', 'file_size'
        """
        total_chunks = 0
        processed_docs = []
        failed_docs = []

        for doc in documents:
            try:
                base_metadata = {
                    "file_type": doc.get("file_type", "unknown"),
                    "file_size": doc.get("file_size", 0),
                    "upload_date": doc.get("upload_date", ""),
                }

                chunks_count = self.save_text_embeddings(
                    text_content=doc["text"],
                    source_name=doc["filename"],
                    collection_name=collection_name,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    base_metadata=base_metadata,
                )

                total_chunks += chunks_count
                processed_docs.append({
                    "filename": doc["filename"],
                    "chunks": chunks_count,
                    "status": "success"
                })

            except Exception as e:
                failed_docs.append({
                    "filename": doc["filename"],
                    "error": str(e),
                    "status": "failed"
                })

        return {
            "total_chunks": total_chunks,
            "processed_documents": processed_docs,
            "failed_documents": failed_docs,
            "success_count": len(processed_docs),
            "failure_count": len(failed_docs)
        }