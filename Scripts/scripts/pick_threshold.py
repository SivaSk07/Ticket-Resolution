import csv
from pathlib import Path

from app.rag import search_articles

holdout = set(Path("data/eval/holdout_ids.txt").read_text().split())

in_scope = []
with open("data/eval/tickets.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["ticket_id"] in holdout or row["expected_action"] != "resolve":
            continue
        in_scope.append(search_articles(row["ticket_text"], k=1)[0]["score"])

lines = Path("data/eval/out_of_scope.txt").read_text(encoding="utf-8").splitlines()
oos = [search_articles(line, k=1)[0]["score"] for line in lines if line.strip()]

in_scope.sort()
p10 = in_scope[int(len(in_scope) * 0.1)]
print(f"In-scope tickets: {len(in_scope)}  min {in_scope[0]:.3f}  "
      f"10th percentile {p10:.3f}  median {in_scope[len(in_scope) // 2]:.3f}")
print(f"Out-of-scope questions: {len(oos)}  max {max(oos):.3f}  "
      f"mean {sum(oos) / len(oos):.3f}")

if max(oos) < p10:
    print(f"Suggested MIN_RETRIEVAL_SCORE: {round((max(oos) + p10) / 2, 2)}")
else:
    print("Overlap: some out-of-scope scores reach into the in-scope range.")
    print(f"Safer choice: {round(max(oos) + 0.01, 2)} (more escalations, fewer wrong answers)")