"""Run the five supplied questions without exposing expected answers to retrieval."""
import json
from pathlib import Path

from rag import answer


def run(cases):
    if len(cases) != 5:
        raise ValueError("Provide exactly five assessment cases.")
    results = []
    for case in cases:
        question = case["question"]
        actual = answer(question)
        expected = case.get("expected")
        results.append({"question": question, "expected": expected, **actual,
                        "exact_match": None if expected is None else actual["answer"] == expected})
    return results


if __name__ == "__main__":
    results = run(json.loads(Path("assessment.json").read_text(encoding="utf-8")))
    output = json.dumps(results, ensure_ascii=False, indent=2)
    Path("results.json").write_text(output + "\n", encoding="utf-8")
    print(output)
