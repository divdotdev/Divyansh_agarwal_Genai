# NovaPay HR policy assistant

This Python project retrieves passages from the 50-page NovaPay Global Human Resources, Compensation & Benefits Manual and returns extracts with one-based PDF page numbers. It runs locally without an API key.

## Run

Use Python 3.12 and place the assigned searchable PDF at `assigned.pdf` or set `PDF_PATH` to its path.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export PDF_PATH="$HOME/Downloads/novapay_global_hr_manual_50p.pdf"
python rag.py "What is the cliff period for Band-3 ESOP grants?"
python app.py
```

Chroma downloads the all-MiniLM-L6-v2 ONNX model on first use if it is absent from the local cache. Only PDF text enters the collection. Set `CHROMA_PATH` to change the default database directory (`.chroma/`). Keep secrets in environment variables. Local PDFs, database files and .env files are excluded from Git.

## Chat website

Open [Ask HR](http://127.0.0.1:8501) after starting the server with `python app.py`. Type a handbook question or select a topic. Press Enter to send and Shift+Enter for a new line. Each question is answered independently. New chat clears the conversation, which lives only in the current tab.

The Starlette server binds to the local loopback address. It serves the chat page and the question endpoint only. The PDF, database and evaluation files stay outside the web interface.

## Short queries and typos

Try `lave policy`, `patrnity lave` or `hotel limt`. Local spelling correction uses the indexed vocabulary and the query synonym “limit” for “cap”. A short topic can return a full policy passage. Qualifiers still matter. For example, `lave policy for holidays` returns `[not found]` because the manual does not specify holiday leave.

## RAG architecture and workflow

1. Calculate the PDF's SHA-256 digest and open the corresponding local ChromaDB collection. A completed collection skips extraction and document embedding. The application rejects files whose SHA-256 differs from the original NovaPay manual before opening the index.
2. Read each page with pypdf. Remove running headers and footers, and isolate policy text from recurring compliance notes. The assigned PDF produces 100 chunks. Split at sentence and paragraph boundaries, subdivide long spans into 70-word units and group units into chunks of up to 150 words. Within a long section, consecutive chunks share one unit. Separate policy and compliance sections do not overlap. Each chunk carries its page number and a unique ID.
3. Embed chunks in batches with MiniLM and persist vectors, text and metadata through Chroma's PersistentClient.
4. Embed each question and retrieve up to eight chunks by cosine similarity. Require coverage of normalized query terms. Single-topic searches can filter Chroma documents by term before ranking. The cosine similarity minimum is 0.32 except for short topic searches matching policy text. Select the most relevant sentence with at least 80% coverage or keep the passage together for compound questions. Reject generic recordkeeping mentions and check for evidence of the requested quantity, location, reason or timing. Assemble the answer from the retrieved text alone.
5. Import `answer` from `rag.py`. The return format is `{"answer": "…", "sources": [2]}`. When no passage qualifies the function returns `{"answer": "[not found]", "sources": []}`.

Matching is heuristic. Paraphrases may be missed and overlapping terms can select a passage that does not fully answer a question. Scanned pages need a text layer.

## Assessment

**5 of 5 passed.** Expected answers were transcribed from the manual before running the official questions. The entire PDF was checked for the two missing topics. The test compares both the exact answer and the source list. Only the question reaches `answer()`. The expected values in [assessment.json](assessment.json) are used solely for evaluation.

Run `python assess.py` to print the results, regenerate [results.json](results.json) and write `report.html`. Open that file locally to inspect the report. A mismatch causes a nonzero exit code.

| Question | Expected from the manual | Actual | Source |
|---|---|---|---|
| 1 | 12-month cliff, 25% vested at cliff, 75% over 12 quarters, 48 months total | Exact match | p. 11, §3.1 |
| 2 | `[not found]` | `[not found]` | None |
| 3 | USD 350 per night excluding local occupancy taxes | Exact match | p. 27, §6.2 |
| 4 | Six weeks at full pay, taken within six months of birth or placement | Exact match | p. 39, §8.4 |
| 5 | `[not found]` | `[not found]` | None |

### Q1. What is the cliff period and total vesting schedule for Employee Stock Ownership Plans (ESOPs) granted to Band-3 engineers?

Full-time Band-3 and above engineers receive equity grants under the NovaPay 2026 ESOP Plan. All Band-3 ESOP grants are governed by a mandatory 1-year (12-month) cliff period, at the completion of which 25% of the granted options vest. The total vesting schedule is 4 years (48 months), with the remaining 75% vesting in equal quarterly installments over the subsequent 12 quarters.

*Page 11*

### Q2. Which items are listed on the 4th-floor cafeteria lunch menu for this Friday?

[not found]

*No supporting page*

### Q3. What is the maximum daily hotel-lodging reimbursement limit, in USD, for employee business travel to Tier-1 international cities?

For Tier-1 international cities (specifically London, New York, Tokyo, Zurich, and Singapore), the maximum daily hotel lodging reimbursement cap is $350 USD per night (excluding local occupancy taxes).

*Page 27*

### Q4. How many weeks of paid paternity leave are full-time employees entitled to, and within what period after the child's birth must the leave be taken?

All full-time NovaPay employees globally are entitled to 6 weeks (30 working days) of 100% paid paternity leave following the birth or legal adoption of a child. This 6-week paid paternity leave must be taken within 6 months (26 weeks) of the date of birth or adoption placement.

*Page 39*

### Q5. What annual percentage rate (APR) is charged on NovaPay's consumer gold credit card?

[not found]

*No supporting page*

## Execution screenshot

![Generated assessment report with five passing cases](execution.png)

## Integration test

```sh
python -m pip install -r requirements-dev.txt
python -m unittest -v
```

The test creates a temporary two-page fixture and isolated database to check page attribution, missing information, index reuse and rejection of an unrelated PDF. With the manual present, tests also exercise the chat endpoint with five questions and nine unsupported questions plus six short or misspelled queries.
