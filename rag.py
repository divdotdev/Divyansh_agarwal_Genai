"""Single-document extractive RAG with a persistent, content-addressed index."""
import argparse
import hashlib
import json
import os
import re
from difflib import get_close_matches
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from pypdf import PdfReader


MANUAL_SHA256 = "fe74f4ce96b8d0c1a2b11ad97b78e733b0b8bc63b2edf0e637f8ab1a56e24ba7"


def chunks(path):
    """Keep page boundaries and overlap by one sentence where possible."""
    for page, pdf_page in enumerate(PdfReader(path).pages, 1):
        text = pdf_page.extract_text() or ""
        # Separate repeated running matter from the policy body.
        text = re.split(r"={20,}\s*", text, maxsplit=1)[-1]
        text = re.sub(r"(?m)^Page \d+ of \d+ \|.*$", "", text)
        text = re.sub(r"(?m)^SECTION [\d.]+: .*\n", "", text)
        text = re.sub(r"(?m)^ *Operational Compliance Note", "\n\nOperational Compliance Note", text)
        units = []
        for part in re.split(r"(?<=[.!?])\s+|\n\s*\n", text):
            if part.startswith("Operational Compliance Note") and units:
                yield f"p{page}-policy", page, "\n".join(units)
                units = []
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
def index(data, digest, directory):
    client = chromadb.PersistentClient(
        path=directory, settings=Settings(anonymized_telemetry=False)
    )
    model = DefaultEmbeddingFunction()
    collection = client.get_or_create_collection(
        name="minilm-v2-" + digest, embedding_function=None,
        metadata={"hnsw:space": "cosine"},
    )
    if not (collection.metadata or {}).get("complete"):
        rows = list(chunks(BytesIO(data)))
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


def manual_index():
    path = Path(os.getenv("PDF_PATH", "assigned.pdf")).resolve()
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != MANUAL_SHA256:
        raise ValueError("PDF does not match the assigned NovaPay manual.")
    return index(data, digest, os.getenv("CHROMA_PATH", ".chroma"))


@lru_cache(maxsize=1)
def vocabulary(collection_id, directory):
    # Cache the spelling vocabulary separately for each persistent collection.
    db, _ = manual_index()
    documents = db.get(include=["documents"])["documents"]
    return sorted(set(re.findall(r"[a-z]+", " ".join(documents).lower())) | {"limit"})


def normalize(question, db):
    """Repair likely spelling slips without dropping unfamiliar qualifiers."""
    words = vocabulary(str(db.id), os.getenv("CHROMA_PATH", ".chroma"))

    def correct(match):
        token = match.group()
        word = token.lower()
        if len(word) < 4 or word in STOP or word in words or word.rstrip("s") in words:
            return token
        # Preserve distinct categories such as maternity versus paternity.
        choices = [w for w in words if w[0] == word[0] and abs(len(w) - len(word)) <= 1]
        matches = get_close_matches(word, choices, n=2, cutoff=0.84)
        if len(matches) != 1:
            return token
        candidate = matches[0]
        if len(word) != len(candidate):
            short, long = sorted([word, candidate], key=len)
            if any(long[:i] + long[i+1:] == short for i in range(len(long))):
                return candidate
        elif sorted(word) == sorted(candidate) or (
            len(word) >= 7 and sum(a != b for a, b in zip(word, candidate)) == 1
        ):
            return candidate
        return token

    return re.sub(r"\b[a-zA-Z]+\b", correct, question)


def retrieve(question, db, model, keywords):
    # A lone topic can be swamped by repeated boilerplate in the manual.
    # Restrict vector search to documents containing that topic when possible.
    filters = {}
    if len(keywords) == 1:
        term = next(iter(keywords))
        if len(term) >= 4 and term.isalpha():
            filters["where_document"] = {"$regex": f"(?i)\\b{term}"}
    result = db.query(query_embeddings=model([question]), n_results=min(8, db.count()),
                      include=["documents", "metadatas", "distances"], **filters)
    return list(zip(result["documents"][0], result["metadatas"][0], result["distances"][0]))


STOP = set("""a an the is was were are be do does did have has had in on to from of for
with by and or as at about what which when where who how why can could would should
this that these those it its their any according pdf document please explain describe
list give me tell you i my your long much many after before within under
must required require does get take taken receive please novapay policy per
employee employees company full time specific state total period s pls plz info details regarding""".split())


def terms(text):
    text = re.sub(r"([A-Z][a-z]+ ){2,}[^ ]+ \(([A-Z]{2,}s?)\)", r"\2", text)
    words = re.findall(r"\w+", text.lower().replace("limit", "cap"))
    return {re.sub(r"(?<=\w{3})(?:ing|ed|s)$", "", word)
            for word in words if word not in STOP}


def supports_request(question, passage, keywords):
    """Reject topic-only mentions and passages missing the requested kind of evidence."""
    q = question.lower()
    text = passage.lower()
    if "all routine records associated with" in text and not keywords.intersection(
        {"record", "archiv", "repository", "review", "cycle"}
    ):
        return False
    checks = (
        (r"\bhow (much|many|long)\b", r"\b\d+\b"),
        (r"\bwhere\b", r"\b(repository|portal|cities|location|office at)\b"),
        (r"\bwhy\b", r"\b(because|reason|due to|in order to)\b"),
        (r"\bwhen\b.*\b(?:must|by)\b", r"\b(within|before|prior|by)\b"),
        (r"\bwhen\b", r"\b(within|after|before|following|completion|conclusion|during|prior)\b"),
    )
    return all(not re.search(pattern, q) or re.search(evidence, text)
               for pattern, evidence in checks)


def answer(question: str) -> dict:
    """Return verbatim evidence and one-based PDF pages."""
    missing = {"answer": "[not found]", "sources": []}
    db, model = manual_index()
    question = normalize(question, db)
    keywords = terms(question)
    if not keywords:
        return missing
    candidates = []
    topic = len(keywords) <= 2 and not re.search(
        r"\b(how|who|why|where|when|which|must|can|does|is|are)\b", question, re.I
    )
    for doc, meta, distance in retrieve(question, db, model, keywords):
        if not keywords <= terms(doc):
            continue
        if distance > 0.68 and (not topic or "Reference Clause" in doc or "Compliance Note" in doc):
            continue
        lines = doc.splitlines()
        if "Reference Clause" in doc:
            # Do not treat a topic mentioned only in a heading as a policy.
            lines = [re.sub(r"^.*?\(Reference Clause [\d.]+\)\s*", "", line)
                     for line in lines]
        passage = " ".join(lines).strip()
        if not keywords <= terms(passage) or not terms(passage) - keywords:
            continue
        # Keep related clauses together for multi-part questions.
        if not topic and not re.search(r"\band\b", question, re.I):
            supported = [line for line in lines if supports_request(question, line, keywords)]
            best = max(supported, key=lambda line: len(keywords & terms(line)), default="")
            if len(keywords & terms(best)) >= 0.8 * len(keywords) and terms(best) - keywords:
                passage = best
        if not supports_request(question, passage, keywords):
            continue
        candidates.append((len(keywords & terms(passage)) / len(keywords) - distance,
                           passage, meta["page"]))
    if not candidates:
        return missing
    _, passage, page = max(candidates, key=lambda row: row[0])
    return {"answer": passage, "sources": [page]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    print(json.dumps(answer(parser.parse_args().question), ensure_ascii=False, indent=2))
