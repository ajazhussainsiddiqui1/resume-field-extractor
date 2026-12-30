import argparse
import json
import sys
from pathlib import Path

from config import LABELS_PATH, MODEL_ID, RESUMES_DIR, TODAY
from extractor import extract_resume


def norm(val):
    return (val or "").strip().lower()


def skill_f1(pred, gold):
    p_set = {s.strip().lower() for s in pred}
    g_set = {s.strip().lower() for s in gold}
    if not p_set and not g_set:
        return 1.0, 1.0, 1.0
    if not p_set or not g_set:
        return 0.0, 0.0, 0.0
    tp = len(p_set & g_set)
    p = tp / len(p_set)
    r = tp / len(g_set)
    return p, r, (2 * p * r / (p + r) if (p + r) else 0.0)


def score_example(pred, gold):
    name_ok = norm(pred.get("name")) == norm(gold.get("name"))
    email_ok = norm(pred.get("email")) == norm(gold.get("email"))
    yrs_err = abs(float(pred.get("total_years_experience") or 0.0) - float(gold.get("total_years_experience") or 0.0))
    yrs_ok = yrs_err <= 0.5
    p, r, f1 = skill_f1(pred.get("skills") or [], gold.get("skills") or [])

    overall = (int(name_ok) + int(email_ok) + int(yrs_ok) + f1) / 4.0
    return {
        "file": gold["file"],
        "name_ok": name_ok,
        "email_ok": email_ok,
        "yrs_ok": yrs_ok,
        "yrs_err": yrs_err,
        "skill_p": p,
        "skill_r": r,
        "skill_f1": f1,
        "overall": overall,
        "pred": pred,
        "gold": gold,
    }


def evaluate(model_id=MODEL_ID, preds_path=None, save_preds=None):
    labels = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
    cached = json.loads(Path(preds_path).read_text(encoding="utf-8")) if preds_path else {}

    saved = {}
    results = []
    for gold in labels:
        fname = gold["file"]
        if preds_path:
            pred = cached[fname]
        else:
            text = (RESUMES_DIR / fname).read_text(encoding="utf-8", errors="replace")
            pred = extract_resume(text, model_id=model_id, today=TODAY)
        saved[fname] = pred
        results.append(score_example(pred, gold))

    if save_preds:
        Path(save_preds).write_text(json.dumps(saved, indent=2), encoding="utf-8")

    n = len(results)
    return {
        "count": n,
        "source": preds_path or model_id,
        "name_acc": sum(r["name_ok"] for r in results) / n,
        "email_acc": sum(r["email_ok"] for r in results) / n,
        "years_acc": sum(r["yrs_ok"] for r in results) / n,
        "years_mae": sum(r["yrs_err"] for r in results) / n,
        "skills_p": sum(r["skill_p"] for r in results) / n,
        "skills_r": sum(r["skill_r"] for r in results) / n,
        "skills_f1": sum(r["skill_f1"] for r in results) / n,
        "results": results,
    }


def print_report(summary, top_k=5):
    print(f"\n=== Evaluation ({summary['count']} resumes, source={summary['source']}) ===")
    print(f"Name exact match      : {summary['name_acc']:.1%}")
    print(f"Email exact match     : {summary['email_acc']:.1%}")
    print(f"Years exp (±0.5 yr)   : {summary['years_acc']:.1%}  (MAE: {summary['years_mae']:.2f} yrs)")
    print(
        f"Skills (macro avg)    : P={summary['skills_p']:.1%}  "
        f"R={summary['skills_r']:.1%}  F1={summary['skills_f1']:.1%}"
    )

    worst = sorted(summary["results"], key=lambda r: (r["overall"], -r["yrs_err"]))[:top_k]
    print(f"\n--- {top_k} Worst Failures ---")
    for i, r in enumerate(worst, 1):
        gold_s = {s.lower() for s in r["gold"]["skills"]}
        pred_s = {s.lower() for s in r["pred"]["skills"]}
        missing = sorted(gold_s - pred_s)
        extra = sorted(pred_s - gold_s)

        if r["overall"] == 1.0:
            print(f"{i}. {r['file']} (overall=1.00 - no errors)")
            continue

        print(f"{i}. {r['file']} (overall={r['overall']:.2f})")
        if not r["name_ok"]:
            print(f"   name  : pred={r['pred']['name']!r} | gold={r['gold']['name']!r}")
        if not r["email_ok"]:
            print(f"   email : pred={r['pred']['email']!r} | gold={r['gold']['email']!r}")
        if not r["yrs_ok"]:
            print(
                f"   years : pred={r['pred']['total_years_experience']} | "
                f"gold={r['gold']['total_years_experience']} (err={r['yrs_err']:.1f})"
            )
        if missing or extra:
            print(f"   skills: F1={r['skill_f1']:.2f} missing={missing} extra={extra}")


def main():
    parser = argparse.ArgumentParser(description="Evaluate resume extractor on eval_data/.")
    parser.add_argument("--model", default=MODEL_ID, help="Override MODEL_ID from config.py")
    parser.add_argument("--preds", help="Replay saved predictions JSON offline")
    parser.add_argument("--save-preds", help="Save predictions JSON after running")
    args = parser.parse_args()

    summary = evaluate(model_id=args.model, preds_path=args.preds, save_preds=args.save_preds)
    print_report(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
