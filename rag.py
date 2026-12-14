"""Single-document extractive RAG with a persistent, content-addressed index."""
import argparse
import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from pypdf import PdfReader


def chunks(path):
    """Keep page boundaries and overlap by one sentence where possible."""
    for page, pdf_page in enumerate(PdfReader(path).pages, 1):
        text = pdf_page.extract_text() or ""
        units = []
        for part in re.split(r"(?<=[.!?])\s+|\n\s*\n", text):
            words = part.split()
            for i in range(0, len(words), 70):
                units.append(" ".join(words[i:i+70]))
        start = 0
        while start < len(units):
            end = start + 1
            while end < len(units) and len(" ".join(units[start:end+1]).split()) <= 150:
                end += 1
            yield f"p{page}-{start}", page, "\n".join(units[start:end])
            if end == len(units):
                break
            start = max(start + 1, end - 1)


@lru_cache(maxsize=1)
def index(path, digest, directory):
    client = chromadb.PersistentClient(
        path=directory, settings=Settings(anonymized_telemetry=False)
    )
    model = DefaultEmbeddingFunction()
    collection = client.get_or_create_collection(
        name="minilm-v1-" + digest, embedding_function=None,
        metadata={"hnsw:space": "cosine"},
    )
    if not (collection.metadata or {}).get("complete"):
        rows = list(chunks(path))
        if not rows:
            raise ValueError("The PDF has no extractable text. Supply a searchable PDF.")
        for offset in range(0, len(rows), 64):
            batch = rows[offset:offset+64]
            docs = [row[2] for row in batch]
            collection.upsert(ids=[row[0] for row in batch], documents=docs,
                              metadatas=[{"page": row[1]} for row in batch],
                              embeddings=model(docs))
        collection.modify(metadata={"complete": True, "sha256": digest})
    return collection, model


def retrieve(question):
    path = Path(os.getenv("PDF_PATH", "assigned.pdf")).resolve()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    db, model = index(path, digest, os.getenv("CHROMA_PATH", ".chroma"))
    result = db.query(query_embeddings=model([question]), n_results=min(8, db.count()),
                      include=["documents", "metadatas", "distances"])
    return list(zip(result["documents"][0], result["metadatas"][0], result["distances"][0]))


STOP = set("""a an the is was were are be do does did have has had in on to from of for
with by and or as at about what which when where who how why can could would should
this that these those it its their any according pdf document please explain describe
list give me tell you i my your""".split())


def terms(text):
    return {word.removesuffix("s") if len(word) > 4 else word
            for word in re.findall(r"\w+", text.lower()) if word not in STOP}


def answer(question: str) -> dict:
    """Return verbatim evidence and one-based PDF pages."""
    missing = {"answer": "[not found]", "sources": []}
    keywords = terms(question)
    if not keywords:
        return missing
    candidates = []
    for doc, meta, distance in retrieve(question):
        if distance > 0.68 or not keywords <= terms(doc):
            continue
        lines = doc.splitlines()
        for i, line in enumerate(lines):
            overlap = len(keywords & terms(line)) / len(keywords)
            if overlap < 0.5:
                continue
            passage = line
            if overlap < 1 or line.endswith(("?", ":")) or not terms(line) - keywords:
                passage = " ".join(lines[max(i-1, 0):i+2])
            if keywords <= terms(passage) and terms(passage) - keywords:
                candidates.append((overlap - distance, passage, meta["page"]))
    if not candidates:
        return missing
    _, passage, page = max(candidates, key=lambda row: row[0])
    return {"answer": passage, "sources": [page]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    print(json.dumps(answer(parser.parse_args().question), ensure_ascii=False, indent=2))
