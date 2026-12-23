import csv
import statistics

from app.rag import search_articles

with open("data/eval/tickets.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

hit1 = hit3 = n = 0
top_scores = {"resolve": [], "escalate": []}

for r in rows:
    hits = search_articles(r["ticket_text"], k=3)
    sources = [h["source"] for h in hits]
    top_scores[r["expected_action"]].append(hits[0]["score"])
    if r["expected_action"] == "resolve":
        n += 1
        hit1 += sources[:1] == [r["expected_article"]]
        hit3 += r["expected_article"] in sources

print(f"Resolvable tickets: {n}")
print(f"Hit@1: {hit1 / n:.0%}   Hit@3: {hit3 / n:.0%}")
for action, scores in top_scores.items():
    print(f"{action}: mean top score {statistics.mean(scores):.3f}, "
          f"min {min(scores):.3f}, max {max(scores):.3f}")