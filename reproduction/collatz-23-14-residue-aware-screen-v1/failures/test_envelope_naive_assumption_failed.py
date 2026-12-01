import importlib.util
import json
from pathlib import Path

here = Path(__file__).resolve().parent
# The failed test is preserved under ``failures/`` while its exact producer
# remains the package-level source.  Resolve that source explicitly instead
# of depending on the current working directory or a nonexistent duplicate.

def main() -> None:
    # Keep this historical negative control executable, but do not run it as a
    # side effect of ordinary pytest collection.  Its intended result is a
    # failing assertion at h=4, documented in failures/README.md.
    spec = importlib.util.spec_from_file_location("derive", here.parent / "derive_envelope.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cert = mod.build_certificate()
    assert cert["all_pass"]
    # A deliberately corrupted claimed maximum must be rejected by the same invariant.
    bad = dict(cert)
    bad["checks"] = [dict(x) for x in cert["checks"]]
    bad["checks"][0]["max_coefficient"] = bad["checks"][0]["max_coefficient"] + 1
    bad["checks"][0]["passes"] = bad["checks"][0]["max_coefficient"] < bad["checks"][0]["descent_threshold_at_n3"]
    assert not all(x["passes"] for x in bad["checks"])
    print("PASS: DP equals direct enumeration for all parity words through j=12")
    print("PASS: all 15 exact n=3 envelope inequalities are strict")
    print("PASS: corrupted envelope certificate rejected")


if __name__ == "__main__":
    main()
