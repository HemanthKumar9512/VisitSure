"""Answers from the FAQ and price list, checked in code before the customer hears them."""
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore

from app import config, llm

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
TOP_K = 3
# "local" runs on this computer. "gemini" is for hosting, where the local model needs too much memory.
PROVIDER = os.getenv("EMBEDDINGS", "local")
# Measured by scripts/tune_threshold.py for each model; see docs/RAG_THRESHOLD.md
MIN_SCORE = {"local": 0.35, "gemini": 0.72}[PROVIDER]
# Citing one of these means a person still has to give the real answer.
NEEDS_HUMAN = {"price-final-cost"}


@dataclass(frozen=True)
class RagResult:
    answer: str | None
    needs_human: bool
    source_ids: list[str] = field(default_factory=list)
    note: str = ""


class LocalEmbeddings(Embeddings):
    """A small multilingual model that runs on the CPU, so there is no embedding API."""

    def __init__(self) -> None:
        from fastembed import TextEmbedding
        cache = os.getenv("FASTEMBED_CACHE_PATH", str(config.ROOT / ".cache" / "fastembed"))
        self._model = TextEmbedding(EMBEDDING_MODEL, cache_dir=cache)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class GeminiEmbeddings(Embeddings):
    """Hosted embeddings. This model expects the task to be written into the text."""

    def __init__(self) -> None:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        self._model = GoogleGenerativeAIEmbeddings(model="gemini-embedding-2", output_dimensionality=768)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._model.embed_documents([f"title: none | text: {text}" for text in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._model.embed_documents([f"task: question answering | query: {text}"])[0]


def load_documents() -> list[Document]:
    """One document per '## [id] question' section."""
    documents = []
    for name in ("faq.md", "price_list.md"):
        content = (config.ROOT / "data" / name).read_text(encoding="utf-8")
        for doc_id, body in re.findall(r"^## \[([\w-]+)\] (.+?)(?=^## |\Z)", content, re.M | re.S):
            documents.append(Document(id=doc_id, page_content=body.strip(), metadata={"file": name}))
    return documents


@lru_cache
def get_store() -> InMemoryVectorStore:
    store = InMemoryVectorStore(GeminiEmbeddings() if PROVIDER == "gemini" else LocalEmbeddings())
    store.add_documents(load_documents())
    return store


def search(question: str) -> list[tuple[Document, float]]:
    return get_store().similarity_search_with_score(question, k=TOP_K)


def answer_question(question: str, language: str) -> RagResult:
    found = {doc.id: doc.page_content for doc, score in search(question) if score >= MIN_SCORE}
    if not found:
        return RagResult(None, True, note="nothing relevant in the FAQ or price list")
    sources = "\n\n".join(f"[{doc_id}]\n{body}" for doc_id, body in found.items())
    reply = llm.answer_from_sources(question, sources, language)
    if not reply.answerable:
        return RagResult(None, True, note="the sources do not contain the answer")
    problem = check_answer(reply.answer, reply.source_ids, found)
    if problem:
        return RagResult(None, True, note=problem)
    return RagResult(reply.answer, bool(NEEDS_HUMAN & set(reply.source_ids)), reply.source_ids)


def check_answer(answer: str, source_ids: list[str], sources: dict[str, str]) -> str | None:
    """Return why the answer must be rejected, or None if it is safe to say."""
    if not answer.strip() or not source_ids or not set(source_ids) <= set(sources):
        return "answer rejected: it has no valid source"
    cited = " ".join(sources[doc_id] for doc_id in source_ids)
    invented = numbers_in(answer) - numbers_in(cited)
    if invented:
        return f"answer rejected: {sorted(invented)} is not in the source"
    return None


def numbers_in(text: str) -> set[float]:
    # float() also reads Devanagari digits, so ₹२९९ and ₹299 are the same number
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", text))}
