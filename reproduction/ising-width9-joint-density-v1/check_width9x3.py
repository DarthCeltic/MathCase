import argparse
import hashlib
import importlib.util
import json
import platform
import sys
import time
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description="Exact periodic 8x3 Ising histogram cross-check")
    ap.add_argument("--max-seconds", type=int, default=180)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    start = time.monotonic()
    base_path = Path(__file__).resolve().parents[1] / "ising-width7-joint-density-v1" / "check_width7x3.py"
    spec = importlib.util.spec_from_file_location("width7_checker", base_path)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    base.W, base.H, base.N, base.TOTAL = 9, 3, 27, 1 << 27
    base.RUN_START, base.MAX_SECONDS = start, args.max_seconds
    out = Path(args.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        direct, edge_count = base.direct_hist()
        direct_elapsed = time.monotonic() - start
        transfer = base.transfer_hist(True)
        transfer_elapsed = time.monotonic() - start - direct_elapsed
        same = direct == transfer
        damaged_rejected = base.transfer_hist(False) != direct
        profiles, failures = base.profile_check(direct)
        receipt = {
            "status": "PASS_EXACT_FINITE_CHECK" if same and damaged_rejected else "FAIL_CROSSCHECK",
            "grid": {"width": 9, "height": 3, "periodic": True, "vertices": 27,
                     "edges": edge_count, "assignments": 1 << 27},
            "methods": ["Gray-code direct enumeration", "closed-walk transfer over 8 three-spin column states"],
            "histograms_equal": same,
            "histogram_sha256_compact_json": hashlib.sha256(json.dumps(direct, separators=(",", ":")).encode()).hexdigest(),
            "fixed_up_spin_profiles": profiles,
            "log_concavity_failures": failures,
            "damaged_control": {"control": "transfer method omitting vertical bonds", "rejected": damaged_rejected},
            "runtime_limit_seconds": args.max_seconds,
            "runtime_limit_enforced": True,
            "timing_seconds": {"direct": round(direct_elapsed, 6), "transfer": round(transfer_elapsed, 6),
                               "total": round(time.monotonic() - start, 6)},
            "python": sys.version,
            "platform": platform.platform(),
            "external_calls": 0,
            "wrapper_sha256": sha(Path(__file__).resolve()),
            "base_checker_sha256": sha(base_path),
        }
        receipt["receipt_sha256_self_excluded"] = None
        out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        receipt["receipt_sha256_self_excluded"] = sha(out)
        out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": receipt["status"], "assignments": 1 << 27,
                          "failures": len(failures), "timing_seconds": receipt["timing_seconds"],
                          "output": str(out)}))
        return 0 if receipt["status"] == "PASS_EXACT_FINITE_CHECK" else 1
    except Exception as exc:
        out.write_text(json.dumps({"status": "FAIL", "error": repr(exc),
                                   "runtime_limit_seconds": args.max_seconds}, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "FAIL", "error": repr(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
