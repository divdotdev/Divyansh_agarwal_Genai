# Single-PDF question answering

This Python project retrieves passages from one assigned PDF and returns extracts with one-based PDF page numbers. It runs locally without an API key.

## Run

Use Python 3.12 and place the assigned searchable PDF at `assigned.pdf` or set `PDF_PATH` to its path.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python rag.py "Your question here"
```

Chroma downloads the all-MiniLM-L6-v2 ONNX model on first use if it is absent from the local cache. Only PDF text enters the collection. Set `CHROMA_PATH` to change the default database directory (`.chroma/`). Keep secrets in environment variables. Local PDFs, database files and .env files are excluded from Git.

## Workflow

1. Calculate the PDF's SHA-256 digest and open the corresponding local ChromaDB collection. A completed collection skips extraction and document embedding. A changed PDF gets a separate collection.
2. Read each page with pypdf. Split at sentence and paragraph boundaries, subdivide long spans into 70-word units and group units into chunks of up to 150 words. Consecutive chunks on a page share one unit. Each chunk carries its page number and starting unit ID.
3. Embed chunks in batches with MiniLM and persist vectors, text and metadata through Chroma's PersistentClient.
4. Embed each question and retrieve up to eight chunks by cosine similarity. Filter weak matches and rank candidate passages using term coverage and similarity. Assemble the answer from the retrieved text alone.
5. Import `answer` from `rag.py`. The return format is `{"answer": "…", "sources": [2]}`. When no passage qualifies the function returns `{"answer": "[not found]", "sources": []}`.

Matching is heuristic. Paraphrases may be missed and overlapping terms can select a passage that does not fully answer a question. Scanned pages need a text layer.

## Assessment

Run `python assess.py` with a UTF-8 `assessment.json` array of five objects containing `question` and optional `expected` strings. The runner prints the generated answers, pages and literal comparisons and saves them in `results.json`. Review wording differences manually. Only the question is passed to the pipeline.

The assigned PDF and assessment cases are pending. No assessment results are available yet.

## Integration test

```sh
python -m pip install -r requirements-dev.txt
python -m unittest -v
```

The test creates a temporary two-page fixture and isolated database to check page attribution, missing information, index reuse and PDF replacement.
