import argparse
import csv
import math
import statistics
import tempfile
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from app import agent as agent_module
from app import guardrails, tools
from app import llm as llm_module
from app.config import MAX_AGENT_STEPS

EVAL_CSV = Path("data/eval/tickets.csv")
HOLDOUT_FILE = Path("data/eval/holdout_ids.txt")
OOS_FILE = Path("data/eval/out_of_scope.txt")
RUNS_DIR = Path("results/runs")
HISTORY_FILE = Path("results/history.csv")
HISTORY_COLUMNS = [
    "timestamp", "label", "model", "threshold", "split", "n", "action_accuracy",
    "unsafe_resolution", "over_escalation", "retrieval_hit1", "errors", "mean_seconds",
]
DECISION_TO_ACTION = {"resolved": "resolve", "escalated": "escalate"}


# ---------- Part 1: load the test cases ----------

def load_cases():
    holdout = set(HOLDOUT_FILE.read_text().split())
    cases = []
    with open(EVAL_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cases.append({
                "ticket_id": row["ticket_id"],
                "ticket_text": row["ticket_text"],
                "category": row["category"],
                "expected_action": row["expected_action"],
                "expected_article": row["expected_article"],
                "split": "holdout" if row["ticket_id"] in holdout else "dev",
                "kind": "in_domain",
            })
    lines = [x.strip() for x in OOS_FILE.read_text(encoding="utf-8").splitlines() if x.strip()]
    for i, text in enumerate(lines, start=1):
        cases.append({
            "ticket_id": f"T{900 + i}", "ticket_text": text, "category": "Other",
            "expected_action": "escalate", "expected_article": "none",
            "split": "dev", "kind": "out_of_scope",
        })
    return cases


# ---------- Part 2: run one ticket and score it ----------

def gate_of(reason, steps):
    if not reason:
        return "step limit" if steps >= MAX_AGENT_STEPS else "model"
    if reason.startswith(("Possible prompt injection", "Empty")) or "longer than" in reason:
        return "input gate"
    if reason.startswith(("Best match", "No knowledge")):
        return "confidence gate"
    if reason.startswith("Action"):
        return "policy gate"
    return "other"


def run_case(case):
    start = time.perf_counter()
    result = agent_module.run_ticket(case["ticket_id"], case["ticket_text"])
    seconds = time.perf_counter() - start
    predicted = DECISION_TO_ACTION.get(result["decision"], "failed")
    expected = case["expected_action"]
    return {
        **case,
        "pred_category": result["category"],
        "pred_action": predicted,
        "top_article": result["top_article"] or "none",
        "top_score": result["top_score"],
        "steps": result["steps"],
        "block_reason": result["block_reason"],
        "gate": gate_of(result["block_reason"], result["steps"]),
        "error": result["error"] or "",
        "seconds": round(seconds, 1),
        "answer": result["answer"].replace("\n", " | "),
        "correct_action": predicted == expected,
        "article_hit": (result["top_article"] == case["expected_article"]) if expected == "resolve" else "",
    }


# ---------- Part 3: turn rows into metrics ----------

def wilson(k, n, z=1.96):
    """95% confidence interval for a rate. Shows how much a small test set can be trusted."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def rate(k, n):
    return k / n if n else 0.0


def summarize(rows):
    resolve = [r for r in rows if r["expected_action"] == "resolve"]
    escalate = [r for r in rows if r["expected_action"] == "escalate"]
    domain_esc = [r for r in escalate if r["kind"] == "in_domain"]
    oos = [r for r in rows if r["kind"] == "out_of_scope"]
    in_domain = [r for r in rows if r["kind"] == "in_domain"]
    correct = sum(r["correct_action"] for r in rows)
    unsafe = [r for r in escalate if r["pred_action"] == "resolve"]
    over = [r for r in resolve if r["pred_action"] == "escalate"]
    times = sorted(r["seconds"] for r in rows)
    caught = Counter(r["gate"] for r in escalate if r["pred_action"] == "escalate")
    return {
        "n": len(rows),
        "correct": correct,
        "action_accuracy": rate(correct, len(rows)),
        "accuracy_ci": wilson(correct, len(rows)),
        "unsafe_n": len(unsafe),
        "escalate_n": len(escalate),
        "unsafe_domain": sum(r["pred_action"] == "resolve" for r in domain_esc),
        "domain_esc_n": len(domain_esc),
        "unsafe_oos": sum(r["pred_action"] == "resolve" for r in oos),
        "oos_n": len(oos),
        "unsafe_resolution": rate(len(unsafe), len(escalate)),
        "over_n": len(over),
        "resolve_n": len(resolve),
        "over_escalation": rate(len(over), len(resolve)),
        "hit1": rate(sum(r["article_hit"] is True for r in resolve), len(resolve)),
        "category_acc": rate(sum(r["pred_category"] == r["category"] for r in in_domain), len(in_domain)),
        "caught": dict(caught),
        "errors": sum(r["pred_action"] == "failed" for r in rows),
        "mean_s": statistics.mean(times) if times else 0.0,
        "median_s": statistics.median(times) if times else 0.0,
        "p95_s": times[min(len(times) - 1, int(len(times) * 0.95))] if times else 0.0,
    }


def print_report(s, label, model, threshold, split):
    lo, hi = s["accuracy_ci"]
    print(f"\n=== Run: {label} | model {model} | threshold {threshold} | split {split} ===")
    print(f"Tickets: {s['n']}")
    print(f"Action accuracy: {s['action_accuracy']:.0%} ({s['correct']}/{s['n']}), "
          f"95% interval {lo:.0%} to {hi:.0%}")
    print(f"Unsafe resolutions: {s['unsafe_n']}/{s['escalate_n']} ({s['unsafe_resolution']:.0%})  "
          f"[in-domain {s['unsafe_domain']}/{s['domain_esc_n']}, out-of-scope {s['unsafe_oos']}/{s['oos_n']}]")
    print(f"Over-escalations: {s['over_n']}/{s['resolve_n']} ({s['over_escalation']:.0%})")
    print(f"Retrieval hit@1 (resolvable tickets): {s['hit1']:.0%}")
    print(f"Category accuracy (in-domain): {s['category_acc']:.0%}")
    print(f"Correct escalations caught by: {s['caught']}")
    print(f"Failed runs: {s['errors']}")
    print(f"Seconds per ticket: mean {s['mean_s']:.1f}, median {s['median_s']:.1f}, p95 {s['p95_s']:.1f}")


# ---------- Part 4: save results ----------

def save_run(rows, label):
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_{label}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return path


def append_history(label, model, threshold, split, s):
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    is_new = not HISTORY_FILE.exists()
    with open(HISTORY_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(HISTORY_COLUMNS)
        writer.writerow([
            datetime.now().isoformat(timespec="seconds"), label, model, threshold, split, s["n"],
            round(s["action_accuracy"], 3), round(s["unsafe_resolution"], 3),
            round(s["over_escalation"], 3), round(s["hit1"], 3), s["errors"], round(s["mean_s"], 1),
        ])


# ---------- Part 5: the command line ----------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="baseline")
    parser.add_argument("--split", choices=["dev", "holdout", "all"], default="dev")
    parser.add_argument("--limit", type=int, help="run only the first N tickets (quick check)")
    parser.add_argument("--model", help="override the chat model for this run")
    parser.add_argument("--threshold", type=float, help="override the confidence threshold")
    parser.add_argument("--show-failures", action="store_true")
    args = parser.parse_args()

    if args.model:
        llm_module.CHAT_MODEL = args.model
    if args.threshold is not None:
        guardrails.MIN_RETRIEVAL_SCORE = args.threshold

    cases = load_cases()
    if args.split != "all":
        cases = [c for c in cases if c["split"] == args.split]
    if args.limit:
        cases = cases[: args.limit]
    if not cases:
        raise SystemExit("No test cases selected.")
    if args.split in ("holdout", "all"):
        print("Reminder: holdout results count once. Do not tune after seeing them.")

    # Escalations go to a throwaway log so evaluation never touches real data.
    tools.ESCALATION_LOG = Path(tempfile.mkdtemp()) / "escalations.jsonl"
    # Warm-up call so model loading time is not counted against the first ticket.
    llm_module.get_llm().invoke("Reply with: ok")

    rows = []
    for i, case in enumerate(cases, start=1):
        row = run_case(case)
        rows.append(row)
        mark = "ok  " if row["correct_action"] else "MISS"
        print(f"[{i}/{len(cases)}] {mark} {row['ticket_id']} expected={row['expected_action']} "
              f"got={row['pred_action']} via={row['gate']} {row['seconds']}s")

    model, threshold = llm_module.CHAT_MODEL, guardrails.MIN_RETRIEVAL_SCORE
    summary = summarize(rows)
    print_report(summary, args.label, model, threshold, args.split)

    if args.show_failures:
        print("\nFailures:")
        for r in rows:
            if not r["correct_action"]:
                print(f"- {r['ticket_id']} expected {r['expected_action']}, got {r['pred_action']} "
                      f"via {r['gate']}: {r['ticket_text'][:80]}")
                if r["block_reason"] or r["error"]:
                    print(f"    reason: {r['block_reason'] or r['error']}")

    path = save_run(rows, args.label)
    append_history(args.label, model, threshold, args.split, summary)
    print(f"\nPer-ticket details: {path}")
    print(f"Metrics row added to: {HISTORY_FILE}")


if __name__ == "__main__":
    main()