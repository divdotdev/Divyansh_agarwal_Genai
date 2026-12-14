# NovaPay HR policy assistant

This Python project retrieves passages from the 50-page NovaPay Global Human Resources, Compensation & Benefits Manual and returns extracts with one-based PDF page numbers. It runs locally without an API key.

## Run

Use Python 3.12. Copy the original `novapay_global_hr_manual_50p.pdf` into the project root as `assigned.pdf`. Alternatively, set `PDF_PATH` to the original file’s absolute path. The manual is supplied separately.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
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

The assistant uses extractive retrieval-augmented generation (RAG). [rag.py](rag.py) selects text from retrieved handbook passages. It uses no external answer service.

```mermaid
flowchart TD
    A[Assigned PDF] --> B[Verify SHA-256]
    B --> C{Completed index?}
    C -->|No| D[Extract pages and create overlapping chunks]
    D --> E[Embed chunks with MiniLM]
    E --> F[(Local ChromaDB)]
    C -->|Yes| F
    G[Chat or Python question] --> H[Normalize and embed query]
    H --> I[Retrieve up to eight chunks]
    F --> I
    I --> J{Supporting passage found?}
    J -->|Yes| K[Return extract and page number]
    J -->|No| L[Return missing-answer marker and empty sources]
```

### Building and reusing the index

1. **PDF ingestion.** Check the file’s SHA-256 against the assigned manual before opening its collection. On first use, pypdf extracts text from all 50 pages. The pipeline removes running headers and footers and separates policy text from recurring compliance notes.
2. **Text chunking.** Split at sentence and paragraph boundaries. Divide long spans into units of up to 70 words and group them into chunks of up to 150 words. Adjacent chunks within a long section share one unit. Overlap stops at page and section boundaries. The manual produces 100 chunks with unique IDs and one-based page numbers.
3. **Embedding generation.** Chroma’s default embedding function runs the all-MiniLM-L6-v2 ONNX model locally in batches of up to 64 chunks.
4. **ChromaDB persistence.** A `PersistentClient` stores vectors, text, IDs and page metadata in a cosine-distance collection keyed by the manual’s digest and index version. A completed collection is reused on later runs. Only new questions need embedding.

### Answering a question

1. Normalize the question, correct likely spelling errors and embed it with the same MiniLM model. For a single topic, the retriever can filter by term before ranking.
2. Retrieve up to eight chunks by cosine similarity. Require coverage of normalized query terms. The minimum similarity is 0.32 except for short topic searches matching policy text.
3. Check for the requested evidence, such as a quantity or deadline. Prefer a sentence covering at least 80% of the query terms when appropriate. Keep related sentences together for compound questions.
4. Return the selected extract with its PDF page. If no passage qualifies, return exactly `{"answer": "[not found]", "sources": []}`.

The required function is `def answer(question: str) -> dict`. For example, from the project directory run the following Python code.

```python
from rag import answer

print(answer("Where must employees book accommodations for international business travel?"))
```

```json
{
  "answer": "Employees traveling internationally on approved company business must book accommodations through the corporate travel portal.",
  "sources": [27]
}
```

Matching is heuristic. Paraphrases may be missed and overlapping terms can select a passage that does not fully answer a question. Scanned pages need a text layer.

## Assessment

**5 of 5 passed.** Expected answers were transcribed from the manual before running the official questions. The entire PDF was checked for the two missing topics. The test compares both the exact answer and the source list. Only the question reaches `answer()`. The expected values in [assessment.json](assessment.json) are used solely for evaluation.

Run `python assess.py` to print the results, regenerate [results.json](results.json) and write `report.html`. Open that file locally to inspect the report. A mismatch causes a nonzero exit code.

### Expected answers versus actual generated answers

The expected column summarizes the handbook. The generated column reproduces the complete output. The runner checks the full reference text and page list in `assessment.json`.

#### Q1. What is the cliff period and total vesting schedule for Employee Stock Ownership Plans (ESOPs) granted to Band-3 engineers?

| Expected answer | Actual generated answer | Source |
|---|---|---|
| Band-3 grants have a 12-month cliff with 25% vesting then. The remaining 75% vests quarterly over 12 quarters, for 48 months total. | Full-time Band-3 and above engineers receive equity grants under the NovaPay 2026 ESOP Plan. All Band-3 ESOP grants are governed by a mandatory 1-year (12-month) cliff period, at the completion of which 25% of the granted options vest. The total vesting schedule is 4 years (48 months), with the remaining 75% vesting in equal quarterly installments over the subsequent 12 quarters. | Page 11, §3.1 |

#### Q2. Which items are listed on the 4th-floor cafeteria lunch menu for this Friday?

| Expected answer | Actual generated answer | Source |
|---|---|---|
| [not found] | [not found] | No supporting page |

#### Q3. What is the maximum daily hotel-lodging reimbursement limit, in USD, for employee business travel to Tier-1 international cities?

| Expected answer | Actual generated answer | Source |
|---|---|---|
| USD 350 per night, excluding local occupancy taxes. | For Tier-1 international cities (specifically London, New York, Tokyo, Zurich, and Singapore), the maximum daily hotel lodging reimbursement cap is $350 USD per night (excluding local occupancy taxes). | Page 27, §6.2 |

#### Q4. How many weeks of paid paternity leave are full-time employees entitled to, and within what period after the child's birth must the leave be taken?

| Expected answer | Actual generated answer | Source |
|---|---|---|
| Six weeks (30 working days) at full pay, taken within six months (26 weeks) of birth or adoption placement. | All full-time NovaPay employees globally are entitled to 6 weeks (30 working days) of 100% paid paternity leave following the birth or legal adoption of a child. This 6-week paid paternity leave must be taken within 6 months (26 weeks) of the date of birth or adoption placement. | Page 39, §8.4 |

#### Q5. What annual percentage rate (APR) is charged on NovaPay's consumer gold credit card?

| Expected answer | Actual generated answer | Source |
|---|---|---|
| [not found] | [not found] | No supporting page |

## Execution screenshot

![Generated assessment report with five passing cases](execution.png)

## Integration test

```sh
python -m pip install -r requirements-dev.txt
python -m unittest -v
```

The test creates a temporary two-page fixture and isolated database to check page attribution, missing information, index reuse and rejection of an unrelated PDF. With the manual present, tests also exercise the chat endpoint with five questions and nine unsupported questions plus six short or misspelled queries.
