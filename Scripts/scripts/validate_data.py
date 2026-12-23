import csv
import collections
import sys

REQUIRED = [
    "ticket_id", "ticket_text", "category",
    "expected_action", "expected_tool", "expected_article",
]
VALID_ACTIONS = {"resolve", "escalate"}

def main(path):
    errors = []
    categories = collections.Counter()
    actions = collections.Counter()
    seen_ids = set()

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != REQUIRED:
            errors.append(f"Header mismatch: {reader.fieldnames}")
        for line_no, row in enumerate(reader, start=2):
            if row["ticket_id"] in seen_ids:
                errors.append(f"Line {line_no}: duplicate ID {row['ticket_id']}")
            seen_ids.add(row["ticket_id"])
            if not row["ticket_text"].strip():
                errors.append(f"Line {line_no}: empty ticket text")
            if row["expected_action"] not in VALID_ACTIONS:
                errors.append(f"Line {line_no}: invalid action '{row['expected_action']}'")
            categories[row["category"]] += 1
            actions[row["expected_action"]] += 1

    print("Tickets per category:")
    for cat, n in categories.most_common():
        print(f"  {cat}: {n}")
    print("Actions:", dict(actions))
    print(f"Total: {len(seen_ids)}")
    if errors:
        print("\nErrors:")
        for e in errors:
            print(" ", e)
        sys.exit(1)
    print("\nNo errors found.")

if __name__ == "__main__":
    main(sys.argv[1])