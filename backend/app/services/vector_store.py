import hashlib
from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer
from sqlmodel import Session, select

from app.config import settings
from app.models import IngestedFile
from app.services.transcript_parser import parse_transcript_file

SUPPORTED_EXTS = {".vtt", ".docx", ".md", ".txt"}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    """Simple character-window chunker that respects line boundaries where possible."""
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = max(0, end - overlap)
    return chunks


class TranscriptVectorStore:
    def __init__(self) -> None:
        self.client = chromadb.PersistentClient(path=str(settings.chroma_dir))
        self.collection = self.client.get_or_create_collection(name="meeting_transcripts")
        self._embedder: SentenceTransformer | None = None

    @property
    def embedder(self) -> SentenceTransformer:
        # Lazy-load so FastAPI boots instantly
        if self._embedder is None:
            self._embedder = SentenceTransformer(settings.embedding_model)
        return self._embedder

    def sync_folder(self, session: Session, folder: Path | None = None) -> dict:
        target = folder or settings.resolved_transcripts_dir
        target.mkdir(parents=True, exist_ok=True)

        indexed, skipped = [], []

        for path in sorted(target.iterdir()):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTS:
                continue

            file_hash = _sha256(path)
            existing = session.exec(
                select(IngestedFile).where(IngestedFile.file_hash == file_hash)
            ).first()
            if existing:
                skipped.append(path.name)
                continue

            parsed = parse_transcript_file(path)
            chunks = _chunk_text(parsed.text)
            if not chunks:
                skipped.append(path.name)
                continue

            embeddings = self.embedder.encode(chunks).tolist()
            ids = [f"{file_hash[:12]}_chunk_{i}" for i in range(len(chunks))]
            metadatas = [
                {
                    "filename": parsed.filename,
                    "project": parsed.project,
                    "speakers": ", ".join(parsed.speakers),
                    "chunk_index": i,
                }
                for i in range(len(chunks))
            ]

            self.collection.upsert(
                ids=ids,
                documents=chunks,
                embeddings=embeddings,
                metadatas=metadatas,
            )

            session.add(
                IngestedFile(
                    filename=parsed.filename,
                    filepath=str(path),
                    file_hash=file_hash,
                    project=parsed.project,
                    speakers=", ".join(parsed.speakers),
                    chunk_count=len(chunks),
                )
            )
            session.commit()
            indexed.append(parsed.filename)

        return {
            "folder": str(target),
            "indexed": indexed,
            "skipped": skipped,
            "total_chunks": self.collection.count(),
        }

    def search(
        self, query: str, n_results: int = 5, project: str | None = None
    ) -> list[dict]:
        total = self.collection.count()
        if total == 0:
            return []

        q_emb = self.embedder.encode([query]).tolist()
        kwargs: dict = {
            "query_embeddings": q_emb,
            "n_results": min(n_results, total),
        }

        # Filter to this project's transcripts when matching chunks exist
        if project and project != "General":
            matched_ids = self.collection.get(where={"project": project})["ids"]
            if matched_ids:
                kwargs["where"] = {"project": project}
                kwargs["n_results"] = min(n_results, len(matched_ids))

        res = self.collection.query(**kwargs)
        hits = []
        for doc, meta, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            hits.append({"text": doc, "metadata": meta, "distance": round(dist, 4)})
        return hits


vector_store = TranscriptVectorStore()