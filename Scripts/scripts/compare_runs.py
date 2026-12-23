import csv
import sys


def load(path):
    with open(path, encoding="utf-8") as f:
        return {r["ticket_id"]: r for r in csv.DictReader(f)}


before, after = load(sys.argv[1]), load(sys.argv[2])
fixed, broken = [], []
for tid in sorted(set(before) & set(after)):
    was = before[tid]["correct_action"] == "True"
    now = after[tid]["correct_action"] == "True"
    if not was and now:
        fixed.append(tid)
    elif was and not now:
        broken.append(tid)

print(f"Fixed by the change: {len(fixed)} {fixed}")
print(f"Broken by the change: {len(broken)} {broken}")
print(f"Net: {len(fixed) - len(broken):+d} tickets")