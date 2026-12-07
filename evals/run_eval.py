import argparse
import json
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.safety import detect_red_flags
from app.schemas import TriageRequest
from app.triage import run_triage

ROOT = Path(__file__).parent
ORDER = {"self_care": 0, "doctor_visit": 1, "emergency": 2}
LEVELS = ["self_care", "doctor_visit", "emergency"]


def load_cases(path: str) -> list[dict]:
    cases = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def pct(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.1f}%)" if whole else "n/a"


def evaluate_rules(cases: list[dict]) -> None:
    """Checks only the regex safety layer. No API calls, runs instantly."""
    emergencies = [c for c in cases if c["expected"] == "emergency"]
    others = [c for c in cases if c["expected"] != "emergency"]

    missed = [c for c in emergencies if not detect_red_flags(c["symptoms"])]
    false_alarms = [c for c in others if detect_red_flags(c["symptoms"])]

    print("\n=== SAFETY RULES ONLY (no LLM) ===")
    print(f"Emergencies caught by rules : {pct(len(emergencies) - len(missed), len(emergencies))}")
    print(f"False alarms on non-emergency: {pct(len(false_alarms), len(others))}")

    if missed:
        print("\nEmergencies the rules MISSED (the LLM has to catch these):")
        for c in missed:
            print(f"  {c['id']}: {c['symptoms']}")
    if false_alarms:
        print("\nFalse alarms (rules fired but case is not an emergency):")
        for c in false_alarms:
            print(f"  {c['id']} (expected {c['expected']}): {c['symptoms']}")


def evaluate_full(cases: list[dict], delay: float) -> None:
    rows = []
    for i, case in enumerate(cases, 1):
        req = TriageRequest(
            symptoms=case["symptoms"], age=case.get("age"), sex=case.get("sex")
        )
        row = {
            "id": case["id"],
            "symptoms": case["symptoms"],
            "expected": case["expected"],
            "predicted": None,
            "decided_by": None,
            "reasoning": None,
            "error": None,
        }
        try:
            result = run_triage(req)
            row["predicted"] = result.urgency.value
            row["decided_by"] = result.decided_by
            row["reasoning"] = result.reasoning
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {e}"

        rows.append(row)
        print(
            f"[{i}/{len(cases)}] {row['id']}: expected={row['expected']} "
            f"predicted={row['predicted']} ({row['decided_by'] or 'ERROR'})"
        )
        if row["decided_by"] != "safety_rules":
            time.sleep(delay)  # avoid hitting rate limits

    report(rows)


def report(rows: list[dict]) -> None:
    scored = [r for r in rows if r["predicted"]]
    errors = [r for r in rows if r["error"]]

    correct = [r for r in scored if r["predicted"] == r["expected"]]
    under = [r for r in scored if ORDER[r["predicted"]] < ORDER[r["expected"]]]
    over = [r for r in scored if ORDER[r["predicted"]] > ORDER[r["expected"]]]
    emergencies = [r for r in scored if r["expected"] == "emergency"]
    emergencies_caught = [r for r in emergencies if r["predicted"] == "emergency"]
    by_rules = [r for r in scored if r["decided_by"] == "safety_rules"]

    print("\n=== RESULTS ===")
    print(f"Model                : {settings.triage_model}")
    print(f"Cases scored         : {len(scored)} (errors: {len(errors)})")
    print(f"Accuracy             : {pct(len(correct), len(scored))}")
    print(f"Emergency recall     : {pct(len(emergencies_caught), len(emergencies))}")
    print(f"Under-triage rate    : {pct(len(under), len(scored))}   <- the dangerous direction")
    print(f"Over-triage rate     : {pct(len(over), len(scored))}")
    print(f"Decided by rules     : {pct(len(by_rules), len(scored))}")

    confusion = Counter((r["expected"], r["predicted"]) for r in scored)
    print("\nConfusion matrix (rows = expected, columns = predicted)")
    print(f"{'':14}" + "".join(f"{lvl:>14}" for lvl in LEVELS))
    for exp in LEVELS:
        print(f"{exp:14}" + "".join(f"{confusion[(exp, p)]:>14}" for p in LEVELS))

    if under:
        print("\nUNDER-TRIAGED (review these first):")
        for r in under:
            print(f"  {r['id']}: expected {r['expected']}, got {r['predicted']}")
            print(f"      {r['symptoms']}")
    if over:
        print("\nOver-triaged:")
        for r in over:
            print(f"  {r['id']}: expected {r['expected']}, got {r['predicted']}")
    if errors:
        print("\nErrors (not counted in accuracy):")
        for r in errors:
            print(f"  {r['id']}: {r['error'][:120]}")

    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    out_file.write_text(
        json.dumps({"model": settings.triage_model, "rows": rows}, indent=2),
        encoding="utf-8",
    )
    print(f"\nFull results saved to {out_file}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(ROOT / "cases.jsonl"))
    parser.add_argument("--rules-only", action="store_true",
                        help="evaluate only the regex safety layer (no API calls)")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="seconds to wait between LLM calls")
    args = parser.parse_args()

    cases = load_cases(args.cases)
    print(f"Loaded {len(cases)} cases")

    if args.rules_only:
        evaluate_rules(cases)
    else:
        evaluate_full(cases, args.delay)


if __name__ == "__main__":
    main()