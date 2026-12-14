"""Run the five supplied questions without exposing expected answers to retrieval."""
import json
from html import escape
from pathlib import Path

from rag import answer


def run(cases):
    if len(cases) != 5:
        raise ValueError("Provide exactly five assessment cases.")
    results = []
    for case in cases:
        question = case["question"]
        actual = answer(question)
        match = (actual["answer"] == case["expected"] and actual["sources"] == case["pages"])
        results.append({"question": question, "expected": case["expected"],
                        "expected_pages": case["pages"], **actual, "exact_match": match})
    return results


def report(results):
    count = sum(row["exact_match"] for row in results)
    html = f"""<!doctype html><meta charset="utf-8"><title>NovaPay assessment</title>
    <style>
    body{{margin:32px 50px;background:#f4f7f9;color:#142e43;font:17px/1.4 Arial}}
    header,section{{display:grid;grid-template-columns:1fr 165px;gap:26px;align-items:center}}
    header{{background:#142e43;color:white;padding:20px 26px;font-size:24px}}
    section{{padding:18px 26px;border-bottom:1px solid #c9d8e0;background:white}}
    b{{display:block;margin-bottom:7px}}strong{{color:#00745d}}small{{display:block}}
    </style><header>NovaPay &nbsp; / &nbsp; HR policy assessment <span>{count} of 5 passed</span></header>"""
    for i, row in enumerate(results, 1):
        status = "PASS" if row["exact_match"] else "FAIL"
        source = ", ".join(f"Page {n}" for n in row["sources"]) or "No source"
        html += (f'<section><div><b>Q{i} &nbsp; {escape(row["question"])}</b>'
                 f'{escape(row["answer"])}</div><div><strong>{status}</strong>'
                 f'<small>{source}</small></div></section>')
    Path("report.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    results = run(json.loads(Path("assessment.json").read_text(encoding="utf-8")))
    output = json.dumps(results, ensure_ascii=False, indent=2)
    Path("results.json").write_text(output + "\n", encoding="utf-8")
    report(results)
    print(output)
    if not all(row["exact_match"] for row in results):
        raise SystemExit(1)
