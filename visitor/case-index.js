window.MathCaseRegistryIndex = {
  "entries": [
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Saved upstream Nc.eval_one_line module, accepted target and changed-target rejection record; no fresh upstream build, independent theorem contribution, or general English-to-Lean formalizer.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/anthropic-nc-eval-one-line-v1/verify_record.py"
        ],
        "evidence_class": [
          "lean/formal-check",
          "source-replay",
          "bounded-search",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker verifies the pinned upstream source record, accepted target, changed-target diagnostic and saved Lean metadata.",
          "type": "object"
        },
        "receipt_format": {
          "evidence_paths": [
            "reproduction/anthropic-nc-eval-one-line-v1/evidence/lean-run.json",
            "reproduction/anthropic-nc-eval-one-line-v1/evidence/eval-1.receipt.json",
            "reproduction/anthropic-nc-eval-one-line-v1/evidence/eval-0.receipt.json"
          ],
          "kind": "package-evidence-json",
          "native_receipt": null,
          "schema": "mathcase-anthropic-nc-eval-one-line-record-v1",
          "verification_command": [
            "python -I -B reproduction/anthropic-nc-eval-one-line-v1/verify_record.py"
          ]
        },
        "source": {
          "license": "Upstream license and notice accompany the saved source; MathCase verifies pinned bytes and does not claim ownership of the theorem.",
          "readme": "reproduction/anthropic-nc-eval-one-line-v1/README.md",
          "repository": "anthropics/formal-math",
          "revision": "11b6c7e3c927df2658f513b6b68ea7f8929c62c5"
        },
        "toolchain": {
          "dependencies": [],
          "recorded_lean": "Lean 4.33.1 with Mathlib 0df444a360eaa60ab8c11dca51a86af692955474",
          "runtime": "Python 3.10+ for the saved-record checker"
        }
      },
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "anthropic-nc-eval-one-line-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_record.py"
          ],
          "runtime": "Python 3",
          "version": "saved Lean 4.33.1 record; no Lean or network invoked"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/anthropic-nc-eval-one-line-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "0c46b26d16c088a8562371a1906746451b62a2e010ff54eb7be678756f371cc7",
        "version": "v1"
      },
      "path": "reproduction/anthropic-nc-eval-one-line-v1",
      "purpose": "Choose a point u and draw the line from the origin to u. At parameter 1 you arrive at u, so evaluating a polynomial along that line gives the same value as evaluating it at u. At parameter 0, you are at the origin. For the polynomial p(x) = x and point u = 1, the two values ar...",
      "readme": "reproduction/anthropic-nc-eval-one-line-v1/README.md",
      "receipt_format": {
        "evidence_paths": [
          "reproduction/anthropic-nc-eval-one-line-v1/evidence/lean-run.json",
          "reproduction/anthropic-nc-eval-one-line-v1/evidence/eval-1.receipt.json",
          "reproduction/anthropic-nc-eval-one-line-v1/evidence/eval-0.receipt.json"
        ],
        "kind": "package-evidence-json",
        "native_receipt": null,
        "schema": "mathcase-anthropic-nc-eval-one-line-record-v1",
        "verification_command": [
          "python -I -B reproduction/anthropic-nc-eval-one-line-v1/verify_record.py"
        ]
      },
      "replay_command": "reproduction/anthropic-nc-eval-one-line-v1/verify_record.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/anthropic-nc-eval-one-line-v1",
      "status": "documented",
      "title": "Replaying Anthropic\u2019s polynomial evaluation lemma"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [
        "reproduction/collatz-23-14-monotone-envelope-v1/basis-run.json",
        "reproduction/collatz-23-14-monotone-envelope-v1/small-audit.json",
        "reproduction/collatz-23-14-monotone-envelope-v1/small-crosscheck.json"
      ],
      "id": "collatz-23-14-monotone-envelope-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python 3",
          "version": "stdlib-only arithmetic controls"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-23-14-monotone-envelope-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "3dac6c29d5ab40641cea6532bd228d48a03047ff24d572105dba9c83e1525aaa",
        "version": "v1"
      },
      "path": "reproduction/collatz-23-14-monotone-envelope-v1",
      "purpose": "This package records a small arithmetic refactor of the existing 23/14 bounded-descent argument. It is not a new Collatz theorem, a convergence result, or a density claim.",
      "readme": "reproduction/collatz-23-14-monotone-envelope-v1/README.md",
      "receipt_format": {
        "extensions": [],
        "kind": "package-native-undisclosed",
        "verification": "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-23-14-monotone-envelope-v1",
      "status": "documented",
      "title": "Collatz 23/14 monotone envelope"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-23-14-residue-aware-screen-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library plus g++ C++17 compiler",
          "version": "Python 3.10+; g++ C++17"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-23-14-residue-aware-screen-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "a31447f92e90094720c2088b4600134f5d92c8a034aa025d7c68ed0a923e1f02",
        "version": "v1"
      },
      "path": "reproduction/collatz-23-14-residue-aware-screen-v1",
      "purpose": "The existing Lean-checked 23/14 result is bounded: when the first 23 accelerated Collatz inputs contain at most 14 odd steps, the ordinary sequence is below its start by step 23 + h. There are 7,507,638 such parity words among the 2^23 possible words. This package checks that...",
      "readme": "reproduction/collatz-23-14-residue-aware-screen-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json",
          ".txt"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-23-14-residue-aware-screen-v1",
      "status": "documented",
      "title": "23/14 Collatz: a residue-aware finite screen"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-24-15-residue-screen-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-24-15-residue-screen-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "7e77228c95840866539365995b2553b4ef3bede4d4ad32f0dc002bbaa40394a8",
        "version": "v1"
      },
      "path": "reproduction/collatz-24-15-residue-screen-v1",
      "purpose": "The existing exploratory 24/15 statement says: for every natural number n at least 3, if at most 15 of the first 24 accelerated Collatz inputs are odd, then the ordinary Collatz iterate at step 24+h is smaller than n, where h is that odd-input count. The existing Lean receipt...",
      "readme": "reproduction/collatz-24-15-residue-screen-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-24-15-residue-screen-v1",
      "status": "documented",
      "title": "Collatz 24/15 residue-aware finite screen (exploratory)"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned Lean replay of 2,652 listed families and a prespecified 456-row finite sample; not global Collatz convergence, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/collatz-affine-family-replay-v1/verify_parity.py",
          "--lean",
          "{lean}",
          "--receipt",
          "{output}/receipt.json",
          "--timeout",
          "180"
        ],
        "evidence_class": [
          "lean/formal-check",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the runner compiles the pinned five-module theorem and prespecified 456-row sample.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-affine-family-replay-v1/replay-receipt.json",
          "schema": "mathcase-standalone-lean-replay-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-affine-family-replay-v1/verify_parity.py --lean PATH_TO_LEAN_4_33_1 --receipt PATH_TO_OUTPUT/receipt.json --timeout 180"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; Lean source terms remain authoritative.",
          "readme": "reproduction/collatz-affine-family-replay-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned M20 table, Outside456 sample and five-module Lean replay are package-local"
          ],
          "runtime": "Lean 4.33.1 required; no automatic download"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-affine-family-replay-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_parity.py",
            "--receipt",
            "mathcase-package-check.json",
            "--timeout",
            "180"
          ],
          "runtime": "Python 3 + elan",
          "version": "Lean 4.33.1 (leanprover/lean4:v4.33.1)"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-affine-family-replay-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "9bcef874788e21bb47068d1c86df86ad64cd0f72f3d9859696153088b34f071c",
        "version": "v1"
      },
      "path": "reproduction/collatz-affine-family-replay-v1",
      "purpose": "For each of 2,652 published coefficient pairs (r,q) and every natural k, 32 ordinary Collatz steps take 1,048,576k+r to 531,441k+q, which is smaller than the start. A separate theorem checks the same conclusion for 456 qualifying pairs from a prespecified, disjoint 4,096-resid...",
      "readme": "reproduction/collatz-affine-family-replay-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-affine-family-replay-v1/replay-receipt.json",
        "schema": "mathcase-standalone-lean-replay-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-affine-family-replay-v1/verify_parity.py --lean PATH_TO_LEAN_4_33_1 --receipt PATH_TO_OUTPUT/receipt.json --timeout 180"
        ]
      },
      "replay_command": "reproduction/collatz-affine-family-replay-v1/verify_parity.py --lean {lean} --receipt {output}/receipt.json --timeout 180",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-affine-family-replay-v1",
      "status": "runnable",
      "title": "Portable replay of the 2,652 listed families and a 456-row sample"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "collatz-at-most-fourteen-of-twenty-three-arithmetic-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_receipt.py",
            "receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-at-most-fourteen-of-twenty-three-arithmetic-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "de2f1d4a370c24ede4a5b066dbd7b6d1058e7eb991a77fe8ad26dc62ae700743",
        "version": "v1"
      },
      "path": "reproduction/collatz-at-most-fourteen-of-twenty-three-arithmetic-v1",
      "purpose": "This package checks every residue class modulo 2^23 for the bounded Collatz filter \u201cat most 14 odd inputs in the first 23 accelerated steps.\u201d Residues 0, 1, and 2 use positive representatives. Each residue is checked",
      "readme": "reproduction/collatz-at-most-fourteen-of-twenty-three-arithmetic-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-at-most-fourteen-of-twenty-three-arithmetic-v1",
      "status": "documented",
      "title": "Finite 14-of-23 residue arithmetic control"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned Lean replay and independent arithmetic audit for a parity-conditioned first drop at the stated threshold; not Collatz convergence, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/verify_at_most_seventeen_27.py",
          "{output}/run"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the runner locates pinned Lean 4.33.1 and writes a fresh run directory.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/evidence/replay-receipt.json",
          "schema": "mathcase-collatz-at-most-seventeen-of-twenty-seven-replay-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/verify_at_most_seventeen_27.py PATH_TO_OUTPUT/run"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; Lean source terms remain authoritative.",
          "readme": "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned five-module Lean replay and arithmetic audit are package-local"
          ],
          "runtime": "Lean 4.33.1 required; no automatic download"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-at-most-seventeen-of-twenty-seven-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py",
            "mathcase-package-run"
          ],
          "runtime": "Python + elan/Lean",
          "version": "Lean 4.33.1 (leanprover/lean4:v4.33.1)"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "228a5f96fac7a3c6489e65b88d4f13c8fe03a8f113ed35868606db0f8eb44719",
        "version": "v1"
      },
      "path": "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1",
      "purpose": "For every natural number n >= 26,018, if at most 17 of its first 27 accelerated Collatz inputs are odd, then an ordinary Collatz iterate is strictly smaller than n by step 44. Review status: the Lean replay and arithmetic audit are recorded, but no separate M0 statement review...",
      "readme": "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/evidence/replay-receipt.json",
        "schema": "mathcase-collatz-at-most-seventeen-of-twenty-seven-replay-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/verify_at_most_seventeen_27.py PATH_TO_OUTPUT/run"
        ]
      },
      "replay_command": "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/verify_at_most_seventeen_27.py {output}/run",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-at-most-seventeen-of-twenty-seven-v1",
      "status": "runnable",
      "title": "A bounded Collatz descent rule from 17 of 27 shortcut moves"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned Lean replay and exhaustive 2^21 residue census for a parity-conditioned first drop; not Collatz convergence, novelty or priority claim.",
        "claim_class": "lean_kernel_checked",
        "command": [
          "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/verify_at_most_thirteen.py",
          "--lean",
          "{lean}",
          "--output",
          "{output}/receipt.json",
          "--evidence-dir",
          "{output}/evidence"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the runner compiles the pinned theorem, exhaustive 2^21 census and boundary controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/runs/owner-local-replay-2026-11-23/replay-receipt.json",
          "schema": "mathcase-collatz-at-most-13-of-21-clean-replay-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-at-most-thirteen-of-twenty-one-v1/verify_at_most_thirteen.py --lean PATH_TO_LEAN_4_33_1 --output PATH_TO_OUTPUT/receipt.json --evidence-dir PATH_TO_OUTPUT/evidence"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; Lean source terms remain authoritative.",
          "readme": "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned theorem sources, 2^21 census and 14-odd boundary audit are package-local"
          ],
          "runtime": "Lean 4.33.1 required; no automatic download"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "lean_kernel_checked",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-at-most-thirteen-of-twenty-one-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py",
            "--output",
            "mathcase-package-check.json",
            "--evidence-dir",
            "mathcase-package-evidence"
          ],
          "runtime": "Python + elan/Lean",
          "version": "Lean 4.33.1 (leanprover/lean4:v4.33.1)"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "7998eb0cbd0c5164595a43862567490de1b51208098cdf9c3e40d20f0e19b24e",
        "version": "v1"
      },
      "path": "reproduction/collatz-at-most-thirteen-of-twenty-one-v1",
      "purpose": "For every natural number n >= 3, if at most 13 of the first 21 accelerated Collatz inputs are odd, then the ordinary Collatz value after 21 + h steps is smaller than n, where h is the number of odd inputs. The endpoint is between ordinary steps 21 and 34. The condition selects...",
      "readme": "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/runs/owner-local-replay-2026-11-23/replay-receipt.json",
        "schema": "mathcase-collatz-at-most-13-of-21-clean-replay-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-at-most-thirteen-of-twenty-one-v1/verify_at_most_thirteen.py --lean PATH_TO_LEAN_4_33_1 --output PATH_TO_OUTPUT/receipt.json --evidence-dir PATH_TO_OUTPUT/evidence"
        ]
      },
      "replay_command": "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/verify_at_most_thirteen.py --lean {lean} --output {output}/receipt.json --evidence-dir {output}/evidence",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-at-most-thirteen-of-twenty-one-v1",
      "status": "runnable",
      "title": "Collatz descent when at most thirteen of twenty-one accelerated inputs are odd"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned Lean replay and exhaustive 2^22 residue census for a parity-conditioned first drop at the stated threshold; not Collatz convergence, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/verify_at_most_thirteen_22.py",
          "--lean",
          "{lean}",
          "--output-dir",
          "{output}/run"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the runner compiles the pinned theorem, exhaustive 2^22 census and boundary controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/verification-summary.json",
          "schema": "mathcase-collatz-at-most-thirteen-of-twenty-two-replay-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-at-most-thirteen-of-twenty-two-v2/verify_at_most_thirteen_22.py --lean PATH_TO_LEAN_4_33_1 --output-dir PATH_TO_OUTPUT/run"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; Lean source terms remain authoritative.",
          "readme": "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned theorem sources, 2^22 census and 14-odd boundary audit are package-local"
          ],
          "runtime": "Lean 4.33.1 required; no automatic download"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "collatz-at-most-thirteen-of-twenty-two-v2",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "verify_at_most_thirteen_22.py",
            "--output-dir",
            "verification/mathcase-package-run"
          ],
          "runtime": "python + elan/Lean",
          "version": "Lean 4.33.1 (leanprover/lean4:v4.33.1)"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "2aa29864ae8d0237e67f19edb58ddf37a5c5669b398a7f084a13cf311e679997",
        "version": "v2"
      },
      "path": "reproduction/collatz-at-most-thirteen-of-twenty-two-v2",
      "purpose": "For every natural number n \u2265 3, if at most 13 of its first 22 accelerated Collatz inputs are odd, then an ordinary Collatz iterate is strictly smaller than n by step 35. More precisely, let h be the number of odd inputs among the first 22 applications of text",
      "readme": "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/verification-summary.json",
        "schema": "mathcase-collatz-at-most-thirteen-of-twenty-two-replay-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-at-most-thirteen-of-twenty-two-v2/verify_at_most_thirteen_22.py --lean PATH_TO_LEAN_4_33_1 --output-dir PATH_TO_OUTPUT/run"
        ]
      },
      "replay_command": "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/verify_at_most_thirteen_22.py --lean {lean} --output-dir {output}/run",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-at-most-thirteen-of-twenty-two-v2",
      "status": "runnable",
      "title": "A bounded Collatz descent rule from 22 parity steps"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned Lean theorem and exhaustive 2^20 residue census for a variable-time first-drop condition; not Collatz convergence, novelty or priority claim.",
        "claim_class": "lean_kernel_checked",
        "command": [
          "reproduction/collatz-at-most-twelve-v1/verify_at_most_twelve.py",
          "--lean",
          "{lean}",
          "--output",
          "{output}/receipt.json"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the runner compiles the pinned theorem, exhaustive 2^20 census and sharpness control.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-at-most-twelve-v1/runs/owner-local-replay-2026-11-23.json",
          "schema": "mathcase-collatz-at-most-twelve-replay-r1",
          "verification_command": [
            "python -I -B reproduction/collatz-at-most-twelve-v1/verify_at_most_twelve.py --lean PATH_TO_LEAN_4_33_1 --output PATH_TO_OUTPUT/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; Lean source terms remain authoritative.",
          "readme": "reproduction/collatz-at-most-twelve-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned Lean source, finite census and sharpness control are package-local"
          ],
          "runtime": "Lean 4.33.1 required; no automatic download"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "lean_kernel_checked",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-at-most-twelve-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_at_most_twelve.py",
            "--output",
            "mathcase-package-check.json"
          ],
          "runtime": "Python + elan/Lean",
          "version": "Lean 4.33.1 (leanprover/lean4:v4.33.1)"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-at-most-twelve-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "e0fd8f366af208fd4a612d18e894ca3beab448e3767c020b437a70a2e1eb802d",
        "version": "v1"
      },
      "path": "reproduction/collatz-at-most-twelve-v1",
      "purpose": "For every natural number n >= 3, if the first 20 accelerated Collatz steps contain at most 12 odd inputs, then the value after exactly 20 + h ordinary steps is smaller than n, where h is that odd-input count. This iterate lies between steps 20 and 32. The qualifying parity pat...",
      "readme": "reproduction/collatz-at-most-twelve-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-at-most-twelve-v1/runs/owner-local-replay-2026-11-23.json",
        "schema": "mathcase-collatz-at-most-twelve-replay-r1",
        "verification_command": [
          "python -I -B reproduction/collatz-at-most-twelve-v1/verify_at_most_twelve.py --lean PATH_TO_LEAN_4_33_1 --output PATH_TO_OUTPUT/receipt.json"
        ]
      },
      "replay_command": "reproduction/collatz-at-most-twelve-v1/verify_at_most_twelve.py --lean {lean} --output {output}/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-at-most-twelve-v1",
      "status": "runnable",
      "title": "Collatz descent when at most twelve of twenty accelerated inputs are odd"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-coefficient-cutoff-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-coefficient-cutoff-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "429acd3803588e5ffa7c57a350408cd6ee0dbbd8aca3feaa4b2394d2091ffbb9",
        "version": "v1"
      },
      "path": "reproduction/collatz-coefficient-cutoff-v1",
      "purpose": "For fixed natural numbers A > B and C, the Lean theorem gives the exact least natural starting value n for which B (n + C) < A (n + 1). If BC < A, the cutoff is 0. Otherwise it is floor((BC-A)/(A-B)) + 1. The proof is an if-and-only-if for every n.",
      "readme": "reproduction/collatz-coefficient-cutoff-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "python -I -B reproduction/collatz-coefficient-cutoff-v1/replay.py  # read the package README for required options",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-coefficient-cutoff-v1",
      "status": "documented",
      "title": "Collatz parity-envelope cutoff lemma"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-envelope-frontier-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-envelope-frontier-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "2cb83d8dc10875bbcaf03242eaad16f1947779cf594dd3c1fcf2f9eb94964cc9",
        "version": "v1"
      },
      "path": "reproduction/collatz-envelope-frontier-v1",
      "purpose": "This package audits the elementary parity-envelope calculation behind several MathCase Collatz cases. It is a reusable arithmetic control, not a new Lean theorem.",
      "readme": "reproduction/collatz-envelope-frontier-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-envelope-frontier-v1",
      "status": "documented",
      "title": "Collatz envelope frontier (finite arithmetic control)"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-envelope-frontier-v2",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-envelope-frontier-v2/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "306cd233499afe1f1f5d430dd5029ba3921b632539e08e54ed5bb0b4904a0755",
        "version": "v1"
      },
      "path": "reproduction/collatz-envelope-frontier-v2",
      "purpose": "This extends the public J <= 64 arithmetic control without changing its claim. For each 1 <= J <= 128, it recomputes the exact strict endpoint threshold for the largest envelope-compatible odd count and the cumulative",
      "readme": "reproduction/collatz-envelope-frontier-v2/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-envelope-frontier-v2",
      "status": "documented",
      "title": "Collatz envelope frontier through 128 steps"
    },
    {
      "capability": "explain-only",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay"
      ],
      "evidence_files": [],
      "id": "collatz-m20-23-14-cross-analysis-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/collatz-m20-23-14-cross-analysis-v1",
      "purpose": "This small reproduction compares two already published, bounded Collatz results. It checks how the 2,652 listed affine families from the M20 replay split under the separate 23-step parity filter. The M20 table lists 2,652 families of the form text",
      "readme": "reproduction/collatz-m20-23-14-cross-analysis-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-m20-23-14-cross-analysis-v1",
      "status": "documented",
      "title": "How the M20 families overlap with the 23/14 filter"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Finite audit of the saved 2,652 rows against the separately checked 12-of-20 rule and Lean receipt; not a new Lean run, global Collatz convergence, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/collatz-m20-twelve-of-twenty-bridge-v1/verify_bridge.py",
          "--output",
          "{output}/bridge.json"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker audits the pinned 2,652 rows, composition sources, saved Lean receipt and wrong-endpoint control.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-m20-twelve-of-twenty-bridge-v1/bridge-receipt.json",
          "output_normalization": [
            "created_utc",
            "wall_seconds"
          ],
          "schema": "mathcase-m20-twelve-of-twenty-finite-bridge-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-m20-twelve-of-twenty-bridge-v1/verify_bridge.py --output PATH_TO_OUTPUT/bridge.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; referenced Lean and composition source terms remain authoritative.",
          "readme": "reproduction/collatz-m20-twelve-of-twenty-bridge-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Recorded Lean 4.33.1 receipt is checked by hash; this bridge does not run Lean"
          ],
          "runtime": "Python 3.10+ exact finite bridge checker"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-m20-twelve-of-twenty-bridge-v1",
      "live_checker": true,
      "package_contract": null,
      "path": "reproduction/collatz-m20-twelve-of-twenty-bridge-v1",
      "purpose": "Every one of the 2,652 published Collatz rows has exactly 12 odd inputs in its first 20 accelerated steps. Its listed endpoint also matches two direct calculations: 20 accelerated steps and 32 ordinary steps. The existing Lean theorem proves the corresponding decrease for ever...",
      "readme": "reproduction/collatz-m20-twelve-of-twenty-bridge-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-m20-twelve-of-twenty-bridge-v1/bridge-receipt.json",
        "output_normalization": [
          "created_utc",
          "wall_seconds"
        ],
        "schema": "mathcase-m20-twelve-of-twenty-finite-bridge-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-m20-twelve-of-twenty-bridge-v1/verify_bridge.py --output PATH_TO_OUTPUT/bridge.json"
        ]
      },
      "replay_command": "reproduction/collatz-m20-twelve-of-twenty-bridge-v1/verify_bridge.py --output {output}/bridge.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-m20-twelve-of-twenty-bridge-v1",
      "status": "runnable",
      "title": "The 2,652 listed families fit one broader checked rule"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Finite saved-data verification of 3,860 candidate rows and 860 selected progression families; not every starting number, not global Collatz convergence, and not a fresh Lean compile.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/collatz-m31-lift-v1/selection/verify_selection.py"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "saved-data"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker matches the pinned 3,860-row membership table to the 860-row family certificate.",
          "type": "object"
        },
        "receipt_format": {
          "evidence_paths": [
            "reproduction/collatz-m31-lift-v1/family-certificate.json",
            "reproduction/collatz-m31-lift-v1/public-evidence-manifest.json",
            "reproduction/collatz-m31-lift-v1/evidence/independent-verification-v3.json"
          ],
          "kind": "saved-data-replay",
          "schema": "mathcase-m31-selection-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-m31-lift-v1/selection/verify_selection.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; cited Collatz and source-dataset terms remain authoritative.",
          "readme": "reproduction/collatz-m31-lift-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "de78adeac5ea52ad9b307b2b3ff27fdb7ae9a190"
        },
        "toolchain": {
          "dependencies": [],
          "recorded_lean": "Lean 4.33.1 source replay is documented separately and is not rerun by this bridge command.",
          "runtime": "Python 3.10+ for the saved-data selection checker"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-m31-lift-v1",
      "live_checker": true,
      "package_contract": null,
      "path": "reproduction/collatz-m31-lift-v1",
      "purpose": "For each of 860 listed starting-number patterns, Lean checked that every number in that pattern becomes smaller after a stated finite number of ordinary Collatz steps. Each pattern has the form r + 2^d k, for every natural number k. The package lists the residue r, step count...",
      "readme": "reproduction/collatz-m31-lift-v1/README.md",
      "receipt_format": {
        "evidence_paths": [
          "reproduction/collatz-m31-lift-v1/family-certificate.json",
          "reproduction/collatz-m31-lift-v1/public-evidence-manifest.json",
          "reproduction/collatz-m31-lift-v1/evidence/independent-verification-v3.json"
        ],
        "kind": "saved-data-replay",
        "schema": "mathcase-m31-selection-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-m31-lift-v1/selection/verify_selection.py"
        ]
      },
      "replay_command": "reproduction/collatz-m31-lift-v1/selection/verify_selection.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-m31-lift-v1",
      "status": "runnable",
      "title": "860 listed Collatz progressions with a proved first drop"
    },
    {
      "capability": "explain-only",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [
        "reproduction/collatz-parity-basis-audit-v1/evidence/screen-v1-failure-audit.json",
        "reproduction/collatz-parity-basis-audit-v1/evidence/screen-v1-invalid.json",
        "reproduction/collatz-parity-basis-audit-v1/evidence/screen-v2.json",
        "reproduction/collatz-parity-basis-audit-v1/evidence/screen-v3-byte-binding.json",
        "reproduction/collatz-parity-basis-audit-v1/evidence/screen-v3.json",
        "reproduction/collatz-parity-basis-audit-v1/evidence/screen-v3.original-crlf.bin"
      ],
      "id": "collatz-parity-basis-audit-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/collatz-parity-basis-audit-v1",
      "purpose": "Five separately Lean-checked parity conditions can be compared on the common space of 32-step parity words. A finite audit counts their union; it is not a new combined Lean theorem and does not close the search for a smaller proof basis. It counted all 2^32 = 4,294,967,296 pos...",
      "readme": "reproduction/collatz-parity-basis-audit-v1/README.md",
      "receipt_format": {
        "extensions": [],
        "kind": "package-native-undisclosed",
        "verification": "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-basis-audit-v1",
      "status": "documented",
      "title": "Collatz parity-filter union audit"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-j26-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-bridge-j26-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "c1e4ca048d01bee9f0fb4dd654814e1697b56c5d2de383be0b3ae35d56b75844",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-bridge-j26-v1",
      "purpose": "This package checks one finite horizon beyond the J=25 bridge. For every integer n < 2^26, it computes 26 accelerated shortcut steps and compares the result with ordinary iteration after the same number of odd steps. It",
      "readme": "reproduction/collatz-parity-bridge-j26-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-j26-v1",
      "status": "documented",
      "title": "Finite Collatz actual-state bridge at J = 26"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-j27-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/collatz-parity-bridge-j27-v1",
      "purpose": "This package checks one finite horizon beyond J=26. For every integer n < 2^27, it computes 27 accelerated shortcut steps and compares the result with ordinary iteration after the same number of odd steps. It also",
      "readme": "reproduction/collatz-parity-bridge-j27-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-j27-v1",
      "status": "documented",
      "title": "Finite Collatz actual-state bridge at J = 27"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_bridge.py",
            "receipt.json",
            "--output",
            "verification/mathcase-package-run/verification.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-bridge-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "db0046aaaac628d9013105cef4c4a4c3a26e65aee6c04bf2a107a48b311701db",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-bridge-v1",
      "purpose": "This package connects the abstract parity-envelope arithmetic to the actual accelerated Collatz state machine on a finite, fully enumerated domain. For every residue 0 <= n < 2^J and every 1 <= J <= 20, it checks:",
      "readme": "reproduction/collatz-parity-bridge-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-v1",
      "status": "documented",
      "title": "Collatz actual-state parity bridge (finite control)"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-v2",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-bridge-v2/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "702c5bd9a97d7bf1c3638d5c50fe0e0b9e66618f9baa41683fd9eb38bb7abf9b",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-bridge-v2",
      "purpose": "This version extends the finite actual-state bridge by one horizon. For every 1 <= J <= 21, it checks every residue n < 2^J by comparing the accelerated shortcut implementation with ordinary iteration after the same number of odd",
      "readme": "reproduction/collatz-parity-bridge-v2/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-v2",
      "status": "documented",
      "title": "Collatz actual-state bridge through J = 21"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-v3",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-bridge-v3/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "0c9d397a1488e84cbbf86955501ec602f00e3f52465f4c16cdfd196744324e5f",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-bridge-v3",
      "purpose": "This version extends the finite actual-state bridge by one horizon. For every 1 <= J <= 22, it checks every residue n < 2^J by comparing the accelerated shortcut implementation with ordinary iteration after the same number of odd",
      "readme": "reproduction/collatz-parity-bridge-v3/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-v3",
      "status": "documented",
      "title": "Collatz actual-state bridge through J = 22"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-v4",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-bridge-v4/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "0771142476cd194e19792f6a7a7cc7f22b993b717ac36ff6db5d08a57106bcff",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-bridge-v4",
      "purpose": "This version extends the finite actual-state bridge by one horizon. For every 1 <= J <= 23, it checks every residue n < 2^J by comparing the accelerated shortcut implementation with ordinary iteration after the same number of odd",
      "readme": "reproduction/collatz-parity-bridge-v4/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-v4",
      "status": "documented",
      "title": "Collatz actual-state bridge through J = 23"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-v5",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-bridge-v5/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "92dde227665ff83e1d09eedfc17eb9b562f78d84da869ac0fb71c2b0acc7b1bc",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-bridge-v5",
      "purpose": "This version extends the finite actual-state bridge by one horizon. For every 1 <= J <= 24, it checks every residue n < 2^J by comparing the accelerated shortcut implementation with ordinary iteration after the same number of odd",
      "readme": "reproduction/collatz-parity-bridge-v5/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-v5",
      "status": "documented",
      "title": "Collatz actual-state bridge through J = 24"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-parity-bridge-v6",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-bridge-v6/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "a98e598240bbf51ea0147dec21848762d1cd894d68189f30d21866a1ace52f53",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-bridge-v6",
      "purpose": "This version extends the finite actual-state bridge by one horizon. For every 1 <= J <= 25, it checks every residue n < 2^J by comparing the accelerated shortcut implementation with ordinary iteration after the same number of odd",
      "readme": "reproduction/collatz-parity-bridge-v6/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-bridge-v6",
      "status": "documented",
      "title": "Collatz actual-state parity bridge through J = 25"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Package release verification for the pinned 23/14 parity-envelope replay and recorded exploratory companions; not a fresh Lean compile, independent review or global Collatz convergence claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/collatz-parity-envelopes-2026-11-v1/envelope-proof-refactor/verify_release.py"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the verifier checks the pinned four-target release, source statements, saved Lean outputs and package hashes.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipts": [
            "reproduction/collatz-parity-envelopes-2026-11-v1/evidence/receipt-23-14.json",
            "reproduction/collatz-parity-envelopes-2026-11-v1/evidence/summary.json"
          ],
          "schema": "mathcase-collatz-parity-envelope-release-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-parity-envelopes-2026-11-v1/envelope-proof-refactor/verify_release.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; pinned Lean sources and their terms remain authoritative.",
          "readme": "reproduction/collatz-parity-envelopes-2026-11-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "5579b4738e39c7d9d6334a0f153bc6340434cea2"
        },
        "toolchain": {
          "dependencies": [
            "The reviewed 23/14 source replay and three exploratory target records remain distinct"
          ],
          "runtime": "Python 3 package verifier; saved Lean 4.33.1 outputs are checked, not rebuilt by this command"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-parity-envelopes-2026-11-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "verify_release.py"
          ],
          "runtime": "Python",
          "version": "3.11+"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-parity-envelopes-2026-11-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "3dc7b43c0ea13cf7c913404bc40e1910215248fd79b7151ecf2f226536c19469",
        "version": "v1"
      },
      "path": "reproduction/collatz-parity-envelopes-2026-11-v1",
      "purpose": "Lean checked four different conditions under which the Collatz sequence falls below its start. Only 23/14 has a human-reviewed statement; the other three remain exploratory. None proves the Collatz conjecture. Install Lean 4.33.1 and make its lean executable available on your...",
      "readme": "reproduction/collatz-parity-envelopes-2026-11-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipts": [
          "reproduction/collatz-parity-envelopes-2026-11-v1/evidence/receipt-23-14.json",
          "reproduction/collatz-parity-envelopes-2026-11-v1/evidence/summary.json"
        ],
        "schema": "mathcase-collatz-parity-envelope-release-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-parity-envelopes-2026-11-v1/envelope-proof-refactor/verify_release.py"
        ]
      },
      "replay_command": "reproduction/collatz-parity-envelopes-2026-11-v1/envelope-proof-refactor/verify_release.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-parity-envelopes-2026-11-v1",
      "status": "runnable",
      "title": "Collatz parity envelopes: bounded first drops"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned Lean replay for the stated six-of-ten and six-of-twelve parity-conditioned first-drop theorem; not Collatz convergence, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/collatz-six-of-ten-lean-v1/replay.py",
          "--lean",
          "{lean}",
          "--output-dir",
          "{output}/run"
        ],
        "evidence_class": [
          "lean/formal-check",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the runner compiles the pinned six-of-ten theorem and records its axiom audit.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-six-of-ten-lean-v1/evidence/official-lean-4.33.1-replay.json",
          "schema": "mathcase-collatz-six-of-ten-replay-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-six-of-ten-lean-v1/replay.py --lean PATH_TO_LEAN_4_33_1 --output-dir PATH_TO_OUTPUT/run"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; Lean source terms remain authoritative.",
          "readme": "reproduction/collatz-six-of-ten-lean-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned WordBound and SixOfTen sources plus axiom audit are package-local"
          ],
          "runtime": "Lean 4.33.1 required; no automatic download"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-six-of-ten-lean-v1",
      "live_checker": true,
      "package_contract": null,
      "path": "reproduction/collatz-six-of-ten-lean-v1",
      "purpose": "This package proves a bounded first-drop theorem. Using the definitions in the existing [WordBound.lean](../collatz-parity-envelopes-2026-11-v1/WordBound.lean), for every natural n \u2265 3, if at most six of the first ten accelerated Collatz inputs are odd, then text ordinaryIter...",
      "readme": "reproduction/collatz-six-of-ten-lean-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-six-of-ten-lean-v1/evidence/official-lean-4.33.1-replay.json",
        "schema": "mathcase-collatz-six-of-ten-replay-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-six-of-ten-lean-v1/replay.py --lean PATH_TO_LEAN_4_33_1 --output-dir PATH_TO_OUTPUT/run"
        ]
      },
      "replay_command": "reproduction/collatz-six-of-ten-lean-v1/replay.py --lean {lean} --output-dir {output}/run",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-six-of-ten-lean-v1",
      "status": "runnable",
      "title": "Collatz six-of-ten: Lean checked first descent"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned Lean replay and finite census for the twelve-of-twenty parity-conditioned descent; not global Collatz convergence, novelty or priority claim.",
        "claim_class": "lean_kernel_checked",
        "command": [
          "reproduction/collatz-twelve-of-twenty-v1/verify_count.py",
          "--lean",
          "{lean}",
          "--output",
          "{output}/count.json"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the runner compiles the pinned twelve-of-twenty target and rejects a one-off count.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/collatz-twelve-of-twenty-v1/count-receipt.json",
          "schema": "mathcase-collatz-twelve-of-twenty-count-replay-v1",
          "verification_command": [
            "python -I -B reproduction/collatz-twelve-of-twenty-v1/verify_count.py --lean PATH_TO_LEAN_4_33_1 --output PATH_TO_OUTPUT/count.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; Lean/Mathlib source terms remain authoritative.",
          "readme": "reproduction/collatz-twelve-of-twenty-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned source modules, saved count receipt and independent census are package-local"
          ],
          "runtime": "Lean 4.33.1 required at runtime; no automatic download"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "lean_kernel_checked",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-twelve-of-twenty-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_count.py",
            "--output",
            "mathcase-package-check.json"
          ],
          "runtime": "Python + Lean",
          "version": "Lean 4.33.1"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-twelve-of-twenty-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "6c751ed322db3afc560ac4444e8832dec6025286a053b96e13cec9d72c86934b",
        "version": "v1"
      },
      "path": "reproduction/collatz-twelve-of-twenty-v1",
      "purpose": "For every natural number whose first 20 accelerated Collatz inputs contain exactly 12 odd values, the value after 32 ordinary Collatz steps is smaller than the start. There are exactly 125,970 such residue classes modulo 1,048,576, and every natural-number progression in each...",
      "readme": "reproduction/collatz-twelve-of-twenty-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/collatz-twelve-of-twenty-v1/count-receipt.json",
        "schema": "mathcase-collatz-twelve-of-twenty-count-replay-v1",
        "verification_command": [
          "python -I -B reproduction/collatz-twelve-of-twenty-v1/verify_count.py --lean PATH_TO_LEAN_4_33_1 --output PATH_TO_OUTPUT/count.json"
        ]
      },
      "replay_command": "reproduction/collatz-twelve-of-twenty-v1/verify_count.py --lean {lean} --output {output}/count.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-twelve-of-twenty-v1",
      "status": "runnable",
      "title": "Twelve odd accelerated inputs give a checked 32-step descent"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "collatz-two-window-first-drop-2026-11-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "analyze_two_windows.py"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-two-window-first-drop-2026-11-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "c670ea4ceb7e3a1d3b9fc02acde72f87c2d2ee2abac1bd079b117ce3c2dafe84",
        "version": "v1"
      },
      "path": "reproduction/collatz-two-window-first-drop-2026-11-v1",
      "purpose": "This package compares two parity filters over the first 24 accelerated Collatz steps. The accelerated map is x \u2192 x/2 for even x and x \u2192 (3x+1)/2 for odd x. An odd count records the parity of the input to each accelerated step. The two matched filters are: The global at-most-15...",
      "readme": "reproduction/collatz-two-window-first-drop-2026-11-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-two-window-first-drop-2026-11-v1",
      "status": "documented",
      "title": "Two-window Collatz first-drop comparison"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [
        "reproduction/collatz-window-atlas-v1/atlas-12-12.json",
        "reproduction/collatz-window-atlas-v1/atlas-16-8.json",
        "reproduction/collatz-window-atlas-v1/atlas-8-16.json",
        "reproduction/collatz-window-atlas-v1/affine-audit-12-12.csv",
        "reproduction/collatz-window-atlas-v1/affine-audit-16-8.csv",
        "reproduction/collatz-window-atlas-v1/affine-audit-8-16.csv"
      ],
      "id": "collatz-window-atlas-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library + g++ C++17",
          "version": "Python 3.10+; MinGW/GCC C++17"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/collatz-window-atlas-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "aaa282932940b6e2cfac68da38a95f1e5631e0392c30329fa6d1106264395a6c",
        "version": "v1"
      },
      "path": "reproduction/collatz-window-atlas-v1",
      "purpose": "This package provides a compiled C++17 command that enumerates exact accelerated-parity windows, builds every upper-cap pair, and records first-drop coverage from the least n \u2265 3 representative of each residue class. Curated JSON atlases cover 12+12, 8+16, and 16+8 windows. Th...",
      "readme": "reproduction/collatz-window-atlas-v1/README.md",
      "receipt_format": {
        "extensions": [],
        "kind": "package-native-undisclosed",
        "verification": "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/collatz-window-atlas-v1",
      "status": "documented",
      "title": "Collatz parity-window first-descent atlas"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Pinned package integrity, exact examples and bounded integer controls, plus saved Lean source-replay identity; this adapter does not claim a fresh Lean build, independent stranger replay, or a general Euclidean-plane formalization.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/coordinate-right-triangle-midpoint-general-v1/verify_package.py"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the package verifier checks the pinned theorem source, examples, stress controls and saved replay evidence.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "schema": "mathcase-coordinate-midpoint-general-package-check-v1",
          "verification_command": [
            "python -I -B reproduction/coordinate-right-triangle-midpoint-general-v1/verify_package.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; pinned Lean/Mathlib sources and upstream terms remain authoritative.",
          "readme": "reproduction/coordinate-right-triangle-midpoint-general-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "efc62fd8c091b92c46bd55ed0486327897d4d78c"
        },
        "toolchain": {
          "dependencies": [
            "Pinned Mathlib 0df444a360eaa60ab8c11dca51a86af692955474 (saved replay evidence; adapter does not compile Lean)"
          ],
          "runtime": "Python 3.10+ package verifier; recorded Lean 4.33.1 source replay"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "coordinate-right-triangle-midpoint-general-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "verify_package.py"
          ],
          "runtime": "Python",
          "version": "3.11+"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/coordinate-right-triangle-midpoint-general-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "3b51244e8eb2b506fc75a924c298d3b4786b78ec20d5868f5e6c1c86b6d006da",
        "version": "v1"
      },
      "path": "reproduction/coordinate-right-triangle-midpoint-general-v1",
      "purpose": "If the two sides meeting at a right angle start at A, then the midpoint of the opposite side is equally far from A, B, and C. This result is about points with real coordinates; it includes the zero-length edge cases allowed by the formal statement. Take A=(0,0), B=(6,0), and C...",
      "readme": "reproduction/coordinate-right-triangle-midpoint-general-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "schema": "mathcase-coordinate-midpoint-general-package-check-v1",
        "verification_command": [
          "python -I -B reproduction/coordinate-right-triangle-midpoint-general-v1/verify_package.py"
        ]
      },
      "replay_command": "reproduction/coordinate-right-triangle-midpoint-general-v1/verify_package.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/coordinate-right-triangle-midpoint-general-v1",
      "status": "runnable",
      "title": "Why is a right triangle's hypotenuse midpoint equally far from its corners?"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Package-file and saved Lean replay identity for the normalized coordinate midpoint theorem; no fresh Lean compilation or general Euclidean formalization in this bridge.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/coordinate-right-triangle-midpoint-v1/verify_package.py"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the package verifier checks the pinned source, manifest and saved replay evidence.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "package-replay",
          "native_receipts": [
            "reproduction/coordinate-right-triangle-midpoint-v1/evidence/anonymous-public-clone-r2-replay.json",
            "reproduction/coordinate-right-triangle-midpoint-v1/evidence/r06-replay-summary.json"
          ],
          "schema": "mathcase-coordinate-midpoint-package-replay-v1",
          "verification_command": [
            "python -I -B reproduction/coordinate-right-triangle-midpoint-v1/verify_package.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; pinned Lean/Mathlib sources and upstream terms remain authoritative.",
          "readme": "reproduction/coordinate-right-triangle-midpoint-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Pinned Mathlib 0df444a360eaa60ab8c11dca51a86af692955474 (recorded replay; no fresh compile in this bridge)"
          ],
          "runtime": "Recorded Lean 4.33.1; Python 3.10+ package verifier"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "coordinate-right-triangle-midpoint-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "verify_package.py"
          ],
          "runtime": "Python",
          "version": "3.11+"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/coordinate-right-triangle-midpoint-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "12369d25d407a9f20e8dd31153adc2128c1aa875ca599ae6e1ac5717a6b084bb",
        "version": "v1"
      },
      "path": "reproduction/coordinate-right-triangle-midpoint-v1",
      "purpose": "For a right triangle with corners A = (0,0), B = (a,0), and C = (0,b), where a and b are positive, the midpoint of the longest side BC is equally far from A, B, and C. Take A = (0,0), B = (6,0), and C = (0,8). The midpoint of BC is M = (3,4). So all three distances are 5. The...",
      "readme": "reproduction/coordinate-right-triangle-midpoint-v1/README.md",
      "receipt_format": {
        "kind": "package-replay",
        "native_receipts": [
          "reproduction/coordinate-right-triangle-midpoint-v1/evidence/anonymous-public-clone-r2-replay.json",
          "reproduction/coordinate-right-triangle-midpoint-v1/evidence/r06-replay-summary.json"
        ],
        "schema": "mathcase-coordinate-midpoint-package-replay-v1",
        "verification_command": [
          "python -I -B reproduction/coordinate-right-triangle-midpoint-v1/verify_package.py"
        ]
      },
      "replay_command": "reproduction/coordinate-right-triangle-midpoint-v1/verify_package.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/coordinate-right-triangle-midpoint-v1",
      "status": "runnable",
      "title": "Why is the midpoint of a right triangle's longest side equally far from its corners?"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "dahan-theorem39-launcher-verification-2026-11-28-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/dahan-theorem39-launcher-verification-2026-11-28-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "b6f50581d9c879d13ee3fe9898e3c8c6cedf3cf4f3ac3cb0bcd009e5a5317ee4",
        "version": "v1"
      },
      "path": "reproduction/dahan-theorem39-launcher-verification-2026-11-28-v1",
      "purpose": "This small record verifies the normal public MathCase launcher, rather than replacing the canonical 500,000-row receipt. On November 28, 2026, a fresh output directory ran the public case ID below: generation exited 0, followed",
      "readme": "reproduction/dahan-theorem39-launcher-verification-2026-11-28-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/dahan-theorem39-launcher-verification-2026-11-28-v1",
      "status": "documented",
      "title": "Dahan Theorem 3.9 launcher verification"
    },
    {
      "capability": "explain-only",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [
        "reproduction/egyptian-fractions-v9/inventory.json"
      ],
      "id": "egyptian-fractions-v9",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/egyptian-fractions-v9",
      "purpose": "inventory.json lists the SHA-256 and byte count for each included campaign data file and source/verification script. It excludes itself. The sanitized legacy failure transcript also carries the SHA-256 of the private original in its entry, documented at the data root. From the...",
      "readme": "reproduction/egyptian-fractions-v9/README.md",
      "receipt_format": {
        "extensions": [],
        "kind": "package-native-undisclosed",
        "verification": "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/egyptian-fractions-v9",
      "status": "documented",
      "title": "Public Erd\u0151s\u2013Straus file inventory"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "formal-papers-audit-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "run_all.py"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/formal-papers-audit-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "430094689fd59d940944897817bffc0d8a7e39a2826894ae50bb745d3546753b",
        "version": "v1"
      },
      "path": "reproduction/formal-papers-audit-v1",
      "purpose": "The corpus contains Lean proofs of the negations of the statements its notes name. The project says its notes should not be read as claims of errors in the papers (formal-papers README at b7acf701). This folder checks a sample of those notes independently. Where we compared a...",
      "readme": "reproduction/formal-papers-audit-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json",
          ".md"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "python -I -B reproduction/formal-papers-audit-v1/verify.py  # read the package README for required options",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/formal-papers-audit-v1",
      "status": "documented",
      "title": "Audit of formal-papers notes: independent checks, Lean replays, and a sort by how much each matters"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Finite arithmetic obstruction under the cited length-1197 Legendre-pair and even-multiplier hypotheses; not unrestricted Hadamard nonexistence, a new order-2396 theorem, or a constructed matrix.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/hadamard-2396-legendre-gate-v1/verify.py"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "proof-candidate",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the verifier checks the pinned finite arithmetic gate and its explicit construction-family scope.",
          "type": "object"
        },
        "receipt_format": {
          "native_receipt": "reproduction/hadamard-2396-legendre-gate-v1/result.json",
          "schema": "mathcase-hadamard-2396-legendre-gate-v1",
          "verification_command": [
            "python -I -B reproduction/hadamard-2396-legendre-gate-v1/verify.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; cited Hadamard argument remains external context",
          "readme": "reproduction/hadamard-2396-legendre-gate-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.10+"
        }
      },
      "capability": "package-replay",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "hadamard-2396-legendre-gate-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "check_gate.py"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/hadamard-2396-legendre-gate-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "35a798f3405bc5b6d27b3ec8ed83da4a2351ac2f37ff0198d80947bd4104a63f",
        "version": "v1"
      },
      "path": "reproduction/hadamard-2396-legendre-gate-v1",
      "purpose": "Order 2396 is (4\\cdot599). A two-circulant-core construction would follow from a Legendre pair of length 1197 on an abelian group of order (1197=9\\cdot7\\cdot19), with both normalized row sums +1. The cited",
      "readme": "reproduction/hadamard-2396-legendre-gate-v1/README.md",
      "receipt_format": {
        "native_receipt": "reproduction/hadamard-2396-legendre-gate-v1/result.json",
        "schema": "mathcase-hadamard-2396-legendre-gate-v1",
        "verification_command": [
          "python -I -B reproduction/hadamard-2396-legendre-gate-v1/verify.py"
        ]
      },
      "replay_command": "reproduction/hadamard-2396-legendre-gate-v1/verify.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/hadamard-2396-legendre-gate-v1",
      "status": "documented",
      "title": "Hadamard order 2396: Legendre-pair arithmetic gate"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "ising-3x3-fixed-up-logconcavity-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_width3_fixed_up.py",
            "--output",
            "mathcase-package-check.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-3x3-fixed-up-logconcavity-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "bbe3d61ecd0b6c835e6954527c020e1f3626c7449d9c17af22f1c7c924296f40",
        "version": "v1"
      },
      "path": "reproduction/ising-3x3-fixed-up-logconcavity-v1",
      "purpose": "For a fixed number of up spins, do the counts of configurations by broken neighboring edges form a log-concave sequence? The earlier 4\u00d73 example already showed that this pattern can fail. This package checks the smaller periodic 3\u00d73 torus. Yes, the same kind of finite failure...",
      "readme": "reproduction/ising-3x3-fixed-up-logconcavity-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-3x3-fixed-up-logconcavity-v1",
      "status": "documented",
      "title": "A smaller finite Ising log-concavity check"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Finite derived census of all six-vertex subsets in the named 251-row archive; not all cubic graphs, not an unrestricted log-concavity theorem, and not a priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-cubic-k6-n28-census-v1/verify.py",
          "--expect",
          "reproduction/ising-cubic-k6-n28-census-v1/result.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "derived-data",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker fetches the pinned upstream graph6 rows and verifies the derived six-subset table.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "derived-table-replay",
          "native_receipt": "reproduction/ising-cubic-k6-n28-census-v1/result.json",
          "schema": "mathcase-ising-cubic-k6-n28-census-v1",
          "verification_command": [
            "python -I -B reproduction/ising-cubic-k6-n28-census-v1/verify.py --expect reproduction/ising-cubic-k6-n28-census-v1/result.json"
          ]
        },
        "source": {
          "license": "The upstream archive is fetched from its original host under its stated terms; MathCase redistributes only derived counts and replay code.",
          "package_revision": "839fdde23132312bf064f407a1caea774bf77b74",
          "readme": "reproduction/ising-cubic-k6-n28-census-v1/README.md",
          "repository": "Klas Markstr\u00f6m cubic graph archive",
          "revision": "cubic_no4_8_n28.g6:b161afb05e68fa083ed2e5c3b66b562f019a7bf56a03dfec79b9259971983e13",
          "url": "http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n28.g6"
        },
        "toolchain": {
          "dependencies": [
            "numpy"
          ],
          "runtime": "Python 3.10+"
        }
      },
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-cubic-k6-n28-census-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify.py",
            "--expect",
            "result.json"
          ],
          "runtime": "Python + NumPy",
          "version": "Python 3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-cubic-k6-n28-census-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "9e7d9ae725ee0a71a207a59c388124064108219debb8789eafd9de6e67f22a76",
        "version": "v1"
      },
      "path": "reproduction/ising-cubic-k6-n28-census-v1",
      "purpose": "This packet publishes a derived table, not the upstream graph archive. It counts the edges crossing from every six-vertex subset to its complement in each of the 251 order-28 cubic graph6 rows at",
      "readme": "reproduction/ising-cubic-k6-n28-census-v1/README.md",
      "receipt_format": {
        "kind": "derived-table-replay",
        "native_receipt": "reproduction/ising-cubic-k6-n28-census-v1/result.json",
        "schema": "mathcase-ising-cubic-k6-n28-census-v1",
        "verification_command": [
          "python -I -B reproduction/ising-cubic-k6-n28-census-v1/verify.py --expect reproduction/ising-cubic-k6-n28-census-v1/result.json"
        ]
      },
      "replay_command": "reproduction/ising-cubic-k6-n28-census-v1/verify.py --expect reproduction/ising-cubic-k6-n28-census-v1/result.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/839fdde23132312bf064f407a1caea774bf77b74/reproduction/ising-cubic-k6-n28-census-v1",
      "status": "documented",
      "title": "Six-mark census on 251 order-28 cubic graphs"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Exact operator and direct-count certificate for connected paths of triangles or squares joined by bridges with six marked sites; not a theorem for arbitrary graphs or a priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-cycle-chain-k6-v1/verify_cycle_chain_k6_replay.py"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "operator-certificate",
          "source-replay",
          "bounded-proof-candidate"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker validates the pinned exact operator receipts and direct-count controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "operator-certificate-replay",
          "native_receipt": "reproduction/ising-cycle-chain-k6-v1/receipt.json",
          "schema": "mathcase-cycle-chain-k6-operator-certificates-v1",
          "verification_command": [
            "python -I -B reproduction/ising-cycle-chain-k6-v1/verify_cycle_chain_k6_replay.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; broader Ising and short-cycle sources remain separately credited.",
          "package_revision": "28d1edcc88061b1883f978fdbceb230ad996cdb5",
          "readme": "reproduction/ising-cycle-chain-k6-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "28d1edcc88061b1883f978fdbceb230ad996cdb5"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.10+"
        }
      },
      "capability": "package-replay",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-cycle-chain-k6-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_cycle_chain_k6_replay.py"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-cycle-chain-k6-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "b808f87492cb328d6f600202d147d4f37267327f0d5cab5360ab2f3b81b4dde1",
        "version": "v1"
      },
      "path": "reproduction/ising-cycle-chain-k6-v1",
      "purpose": "This packet records an exact, bounded result for one explicit family of connected graphs: a path of m disjoint cycles of length g, with one bridge between the distinguished root of each adjacent pair. Exactly six vertices",
      "readme": "reproduction/ising-cycle-chain-k6-v1/README.md",
      "receipt_format": {
        "kind": "operator-certificate-replay",
        "native_receipt": "reproduction/ising-cycle-chain-k6-v1/receipt.json",
        "schema": "mathcase-cycle-chain-k6-operator-certificates-v1",
        "verification_command": [
          "python -I -B reproduction/ising-cycle-chain-k6-v1/verify_cycle_chain_k6_replay.py"
        ]
      },
      "replay_command": "reproduction/ising-cycle-chain-k6-v1/verify_cycle_chain_k6_replay.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/28d1edcc88061b1883f978fdbceb230ad996cdb5/reproduction/ising-cycle-chain-k6-v1",
      "status": "documented",
      "title": "Six-mark cycle-chain operator certificates"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Algebra-only consequence of the released CAP30 formulas; no board enumeration, all-width theorem, or thermodynamic claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-d28-sign-audit-v1/check_sign.py"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker reads the pinned package formulas and receipt.",
          "type": "object"
        },
        "receipt_format": {
          "native_receipt": "reproduction/ising-d28-sign-audit-v1/receipt.json",
          "schema": "mathcase-ising-d28-sign-audit-v1",
          "verification_command": [
            "python -I -B reproduction/ising-d28-sign-audit-v1/check_sign.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; package README governs provenance",
          "readme": "reproduction/ising-d28-sign-audit-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "6f4668a6"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.11+"
        }
      },
      "capability": "package-replay",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-d28-sign-audit-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "check_sign.py",
            "--output",
            "mathcase-package-check.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-d28-sign-audit-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "e06cde17781bd630ac729d8cf987c8ab191c2da33ff084264a9730a81c73907e",
        "version": "v1"
      },
      "path": "reproduction/ising-d28-sign-audit-v1",
      "purpose": "This small package independently expands the three CAP30 formulas and checks their sign transition. It does not enumerate boards and does not import the CAP30 producer, so it is an algebraic consequence check rather than a second",
      "readme": "reproduction/ising-d28-sign-audit-v1/README.md",
      "receipt_format": {
        "native_receipt": "reproduction/ising-d28-sign-audit-v1/receipt.json",
        "schema": "mathcase-ising-d28-sign-audit-v1",
        "verification_command": [
          "python -I -B reproduction/ising-d28-sign-audit-v1/check_sign.py"
        ]
      },
      "replay_command": "reproduction/ising-d28-sign-audit-v1/check_sign.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-d28-sign-audit-v1",
      "status": "documented",
      "title": "CAP30 D28 algebra-only sign audit"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Finite exact D28 sign transition for the stated 4-by-C triangular-torus profile; no all-width theorem or thermodynamic claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-d28-transition-v1/verify_receipt.py",
          "reproduction/ising-d28-transition-v1/receipt.json"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "proof-candidate",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker replays the pinned finite receipt.",
          "type": "object"
        },
        "receipt_format": {
          "native_receipt": "reproduction/ising-d28-transition-v1/receipt.json",
          "schema": "mathcase-ising-d28-transition-v1",
          "verification_command": [
            "python -I -B reproduction/ising-d28-transition-v1/verify_receipt.py reproduction/ising-d28-transition-v1/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; package README governs provenance",
          "readme": "reproduction/ising-d28-transition-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "2813f9fe"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.11+"
        }
      },
      "capability": "package-replay",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "proof-candidate",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-d28-transition-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_receipt.py",
            "receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-d28-transition-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "d7a13885d1653baabbf97eaaec00830fbc056d6dbb49593f75bd3ee3e5aaa89a",
        "version": "v1"
      },
      "path": "reproduction/ising-d28-transition-v1",
      "purpose": "This package records an exact, finite transfer audit for the half-filled periodic triangular torus with four rows and even circumference C. Let Bd(C) count labeled half-filled boards with d crossing edges and define",
      "readme": "reproduction/ising-d28-transition-v1/README.md",
      "receipt_format": {
        "native_receipt": "reproduction/ising-d28-transition-v1/receipt.json",
        "schema": "mathcase-ising-d28-transition-v1",
        "verification_command": [
          "python -I -B reproduction/ising-d28-transition-v1/verify_receipt.py reproduction/ising-d28-transition-v1/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-d28-transition-v1/verify_receipt.py reproduction/ising-d28-transition-v1/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-d28-transition-v1",
      "status": "documented",
      "title": "Finite D28 sign transition on 4-by-C triangular tori"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Pinned finite cubic archive and four-vertex/selected-slice checks under the stated graph assumptions; no unrestricted graph theorem, all-order claim, or new priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-first-cycle-cubic-archive-v1/verify.py",
          "--expect",
          "reproduction/ising-first-cycle-cubic-archive-v1/receipt.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search",
          "proof-candidate",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the package checker replays pinned cubic graph controls and compares its saved receipt. Full archive retrieval remains package-local and network-bound.",
          "type": "object"
        },
        "receipt_format": {
          "native_receipt": "reproduction/ising-first-cycle-cubic-archive-v1/receipt.json",
          "schema": "mathcase-first-girth-cut-counts-v1",
          "verification_command": [
            "python -I -B reproduction/ising-first-cycle-cubic-archive-v1/verify.py --expect reproduction/ising-first-cycle-cubic-archive-v1/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; package README governs external archive provenance",
          "readme": "reproduction/ising-first-cycle-cubic-archive-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "5579b4738e39c7d9d6334a0f153bc6340434cea2"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.10+"
        }
      },
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "proof-candidate"
      ],
      "evidence_files": [],
      "id": "ising-first-cycle-cubic-archive-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/ising-first-cycle-cubic-archive-v1",
      "purpose": "Ryan (DarthCeltic) \u00b7 MathCase \u00b7 Research note prepared with AI assistance Two cubic graphs from Klas Markstr\u00f6m\u2019s archive have the same order, degree, and girth. Their three-vertex counts give opposite answers to one log-concavity test. Each count records how many three-vertex...",
      "readme": "reproduction/ising-first-cycle-cubic-archive-v1/README.md",
      "receipt_format": {
        "native_receipt": "reproduction/ising-first-cycle-cubic-archive-v1/receipt.json",
        "schema": "mathcase-first-girth-cut-counts-v1",
        "verification_command": [
          "python -I -B reproduction/ising-first-cycle-cubic-archive-v1/verify.py --expect reproduction/ising-first-cycle-cubic-archive-v1/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-first-cycle-cubic-archive-v1/verify.py --expect reproduction/ising-first-cycle-cubic-archive-v1/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-first-cycle-cubic-archive-v1",
      "status": "documented",
      "title": "The first cycles and induced-edge counts in regular graphs"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "proof-candidate",
        "product/protocol"
      ],
      "evidence_files": [
        "reproduction/ising-fixed-cardinality-log-concavity-v1/replay/formulas-final.json",
        "reproduction/ising-fixed-cardinality-log-concavity-v1/controls/altered-coefficient-control.json"
      ],
      "id": "ising-fixed-cardinality-log-concavity-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/ising-fixed-cardinality-log-concavity-v1",
      "purpose": "Ryan (DarthCeltic) \u00b7 MathCase \u00b7 version 1 \u00b7 29 November 2026 Wrap a rectangular grid at both pairs of edges. Mark five squares. For each possible boundary length, count the ways to place the marks with that much boundary.",
      "readme": "reproduction/ising-fixed-cardinality-log-concavity-v1/README.md",
      "receipt_format": {
        "extensions": [],
        "kind": "package-native-undisclosed",
        "verification": "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
      },
      "replay_command": "python -I -B reproduction/ising-fixed-cardinality-log-concavity-v1/replay.py  # read the package README for required options",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-fixed-cardinality-log-concavity-v1",
      "status": "documented",
      "title": "Fixed-cardinality boundary counts on wrapped rectangles"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Pinned finite square/rectangular half-filling counts, controls and the recorded Lean inequality; not a thermodynamic-limit theorem, independent stranger proof, or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-fixed-density-log-concavity-v1/verify.py",
          "--verify",
          "reproduction/ising-fixed-density-log-concavity-v1/receipt.json"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search",
          "proof-candidate"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker replays the pinned finite-rectangle receipt and its changed-hypothesis controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipts": [
            "reproduction/ising-fixed-density-log-concavity-v1/receipt.json",
            "reproduction/ising-fixed-density-log-concavity-v1/lean-receipt.json"
          ],
          "schema": "mathcase-ising-fixed-density-replay-v1",
          "verification_command": [
            "python -I -B reproduction/ising-fixed-density-log-concavity-v1/verify.py --verify reproduction/ising-fixed-density-log-concavity-v1/receipt.json"
          ]
        },
        "source": {
          "license": "Article and LaTeX CC BY 4.0; code and replay artifacts Apache-2.0 repository license.",
          "readme": "reproduction/ising-fixed-density-log-concavity-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "8506e16998c6a6574950c0c43818133426d93a64"
        },
        "toolchain": {
          "dependencies": [
            "Recorded Mathlib/Lean source replay and external Python replay; no thermodynamic-limit build in this adapter"
          ],
          "runtime": "Python 3.11+ finite checker; recorded Lean 4.33.1 receipt"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "proof-candidate",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-fixed-density-log-concavity-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify.py",
            "--verify",
            "receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-fixed-density-log-concavity-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "edc49b996b32bd7114bbd8cf58d77c03ac51692da5684e46a95868ca003626ee",
        "version": "v1"
      },
      "path": "reproduction/ising-fixed-density-log-concavity-v1",
      "purpose": "Ryan (DarthCeltic) \u00b7 MathCase replay package v1 \u00b7 29 November 2026 Mark half the squares on an even wrapped rectangle. Count how many arrangements have each possible boundary length. On every such rectangle with both sides",
      "readme": "reproduction/ising-fixed-density-log-concavity-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipts": [
          "reproduction/ising-fixed-density-log-concavity-v1/receipt.json",
          "reproduction/ising-fixed-density-log-concavity-v1/lean-receipt.json"
        ],
        "schema": "mathcase-ising-fixed-density-replay-v1",
        "verification_command": [
          "python -I -B reproduction/ising-fixed-density-log-concavity-v1/verify.py --verify reproduction/ising-fixed-density-log-concavity-v1/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-fixed-density-log-concavity-v1/verify.py --verify reproduction/ising-fixed-density-log-concavity-v1/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-fixed-density-log-concavity-v1",
      "status": "runnable",
      "title": "Failure of boundary-count log-concavity at fixed density on discrete tori"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-fixed-density-rectangles-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_rect_transfer.py",
            "--output",
            "mathcase-package-check.json",
            "rect6x8.json",
            "rect6x10.json",
            "rect8x6.json",
            "rect8x10.json",
            "rect10x8.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-fixed-density-rectangles-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "0f515c5382e892dc5f933b88fb50acc4261ba1ae3c3f0372d7f4fa7b283c9eea",
        "version": "v1"
      },
      "path": "reproduction/ising-fixed-density-rectangles-v1",
      "purpose": "This is a separate compiled check of the proposed half-filling boundary statement on rectangular even tori. It counts configurations with exactly half the sites marked and records the number d of same-spin edges. Here B8,",
      "readme": "reproduction/ising-fixed-density-rectangles-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json",
          ".md"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-fixed-density-rectangles-v1",
      "status": "documented",
      "title": "Rectangular half-filled Ising-torus control"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-fixed-density-transfer-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_low_boundary_transfer.py",
            "--output",
            "mathcase-package-check.json",
            "fixtures/low6.json",
            "fixtures/low8.json",
            "fixtures/low10.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-fixed-density-transfer-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "820124f585dd1a7e29ee6c13e4e9b739bfec096d94dce0e5d4752c4c3e18ed22",
        "version": "v1"
      },
      "path": "reproduction/ising-fixed-density-transfer-v1",
      "purpose": "This companion counts three half-filled square tori by cyclic row transfer. It reproduces the three positive bins used in the fixed-density paper. The written proof handles the general family. This computation covers the",
      "readme": "reproduction/ising-fixed-density-transfer-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-fixed-density-transfer-v1",
      "status": "documented",
      "title": "C++ transfer check for the half-filled Ising counts"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-joint-density-3x10-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/ising-joint-density-3x10-v1",
      "purpose": "For this fixed 3\u00d710 periodic grid, this package counts every spin arrangement by both its number of disagreeing neighboring pairs and its total magnetization. The result is an exact finite table for all 1,073,741,824 labeled arrangements. The table is indexed by B and the numb...",
      "readme": "reproduction/ising-joint-density-3x10-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-joint-density-3x10-v1",
      "status": "documented",
      "title": "Exact joint energy and magnetization counts for a 3\u00d710 Ising torus"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay"
      ],
      "evidence_files": [],
      "id": "ising-profile-log-concavity-counterexample-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "mathcase-package-check.py"
          ],
          "runtime": "python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-profile-log-concavity-counterexample-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "c81f48ab89a941d0c437f375db4e57dcbb40a7eec93ebe7a51afb04938c3bfaa",
        "version": "v1"
      },
      "path": "reproduction/ising-profile-log-concavity-counterexample-v1",
      "purpose": "A natural pattern to test is whether, at each fixed number of up spins, the counts by disagreeing neighboring pairs form a log-concave sequence. This example checks one finite case; it does not claim the pattern is a published conjecture. No. On the periodic 4x3 square grid, a...",
      "readme": "reproduction/ising-profile-log-concavity-counterexample-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-profile-log-concavity-counterexample-v1",
      "status": "documented",
      "title": "A finite Ising log-concavity counterexample"
    },
    {
      "capability": "explain-only",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "source-replay",
        "product/protocol"
      ],
      "evidence_files": [
        "reproduction/ising-square-grid-data-comparison-v1/comparison.json"
      ],
      "id": "ising-square-grid-data-comparison-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/ising-square-grid-data-comparison-v1",
      "purpose": "This finite check compares two MathCase calculations with the exact square-grid tables published by Roland H\u00e4ggkvist, Anders Rosengren, Daniel Andr\u00e9n, Petras Kundrotas, Per H\u00e5kan Lundow, and Klas Markstr\u00f6m. The tables give zero-field energy counts summed over all magnetization...",
      "readme": "reproduction/ising-square-grid-data-comparison-v1/README.md",
      "receipt_format": {
        "extensions": [],
        "kind": "package-native-undisclosed",
        "verification": "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-square-grid-data-comparison-v1",
      "status": "documented",
      "title": "Published square-torus Ising coefficient comparison"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-square-torus-dos-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-square-torus-dos-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "063fce266aaf800059228098e3a43fc4b69e3d56a1a9ffdd15033edc0f8ef2c4",
        "version": "v1"
      },
      "path": "reproduction/ising-square-torus-dos-v1",
      "purpose": "This case tabulates the exact density of states for the zero-field antiferromagnetic nearest-neighbor Ising model on periodic square tori of side L=3,4,5. Spins are \u03c3\u1d62 \u2208 {\u22121,+1} and the coupling convention is text H = \u03a3edges \u03c3\u1d62 \u03c3\u2c7c = alignedbonds \u2212 brokenbonds.",
      "readme": "reproduction/ising-square-torus-dos-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-square-torus-dos-v1",
      "status": "documented",
      "title": "Exact finite Ising densities on periodic square lattices"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search",
        "proof-candidate",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-triangular-c66-boundary-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_nextbins_c66_boundary.py",
            "c66-boundary-receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-triangular-c66-boundary-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "4c38b20ba37b9b0da36c3daa5503b7426ff19f34dca8523b7456693408ca8bbd",
        "version": "v1"
      },
      "path": "reproduction/ising-triangular-c66-boundary-v1",
      "purpose": "This is a small, dependency-free MathCase replay for one exact finite question. On the periodic 4\u00d766 triangular torus, mark exactly half of the 264 sites. Let Bd be the number of labelled boards with d disagreeing physical edges.",
      "readme": "reproduction/ising-triangular-c66-boundary-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-triangular-c66-boundary-v1",
      "status": "documented",
      "title": "Triangular 4\u00d766 boundary counterexample"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "proof-candidate",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-triangular-d28-cap30-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_cap30.py",
            "--verify",
            "receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-triangular-d28-cap30-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "025751498ad493c962cc70d20a9019a58c12d631044466bb27607623c627719b",
        "version": "v1"
      },
      "path": "reproduction/ising-triangular-d28-cap30-v1",
      "purpose": "This package records a checked proof candidate for the half-filled labeled 4-by-even-C triangular torus. It is not an accepted theorem or a priority claim: outside proof review and literature review remain open.",
      "readme": "reproduction/ising-triangular-d28-cap30-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-triangular-d28-cap30-v1",
      "status": "documented",
      "title": "CAP=30 D28 transition proof candidate"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "proof-candidate",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-triangular-fixed-height-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/ising-triangular-fixed-height-v1",
      "purpose": "Ryan (DarthCeltic) \u00b7 MathCase \u00b7 review draft Mark half the vertices on a wrapped triangular strip. Count the configurations at each boundary length. The [written argument](PROOF.md)",
      "readme": "reproduction/ising-triangular-fixed-height-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "python -I -B reproduction/ising-triangular-fixed-height-v1/replay.py  # read the package README for required options",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-triangular-fixed-height-v1",
      "status": "documented",
      "title": "Boundary-count log-concavity on fixed-height triangular tori"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "proof-candidate",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "ising-triangular-tori-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python",
          "version": "3.10+ standard library"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-triangular-tori-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "08ef1050e3c50860a09654b52a8a06f696d6368a96623f562d298e9778a2480d",
        "version": "v1"
      },
      "path": "reproduction/ising-triangular-tori-v1",
      "purpose": "Ryan (DarthCeltic) \u00b7 MathCase \u00b7 version 1 Mark exactly half the vertices on a wrapped triangular strip. Count the boards with each boundary length. At some lengths the middle count is",
      "readme": "reproduction/ising-triangular-tori-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-triangular-tori-v1",
      "status": "documented",
      "title": "Boundary counts on half-filled triangular tori"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Finite width 7 through 40 transfer rows and an exact threshold formula screen; no unrestricted Ising theorem, thermodynamic-limit result, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-width10-transfer-v1/check_three_up_formula.py",
          "--output",
          "{output}/receipt.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search",
          "proof-candidate"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker runs the pinned finite width 7 through 40 transfer screen and formula controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipts": [
            "reproduction/ising-width10-transfer-v1/README.md",
            "reproduction/ising-width10-transfer-v1/receipt.json"
          ],
          "schema": "mathcase-ising-width10-transfer-formula-v1",
          "verification_command": [
            "python -I -B reproduction/ising-width10-transfer-v1/check_three_up_formula.py --output PATH_TO_OUTPUT/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license.",
          "readme": "reproduction/ising-width10-transfer-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Finite transfer rows and direct width-40 three-up control are package-local"
          ],
          "runtime": "Python 3 standard library transfer recurrence"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "ising-width10-transfer-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "check_width10x3.py",
            "--output",
            "verification/mathcase-package-run/receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-width10-transfer-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "9de4d1c3b003d387b2b3cbd41036d4b5f843034fd584417ae690ba2d06a8c846",
        "version": "v1"
      },
      "path": "reproduction/ising-width10-transfer-v1",
      "purpose": "This package computes the exact energy-and-up-spin histogram for the zero-field Ising model on a periodic 10\u00d73 square lattice. It uses a closed walk over the eight possible three-spin columns, so it counts all",
      "readme": "reproduction/ising-width10-transfer-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipts": [
          "reproduction/ising-width10-transfer-v1/README.md",
          "reproduction/ising-width10-transfer-v1/receipt.json"
        ],
        "schema": "mathcase-ising-width10-transfer-formula-v1",
        "verification_command": [
          "python -I -B reproduction/ising-width10-transfer-v1/check_three_up_formula.py --output PATH_TO_OUTPUT/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-width10-transfer-v1/check_three_up_formula.py --output {output}/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width10-transfer-v1",
      "status": "runnable",
      "title": "Periodic 10\u00d73 Ising transfer check"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "source-replay"
      ],
      "evidence_files": [],
      "id": "ising-width3-transfer-identity-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "transfer_check.py",
            "--output",
            "mathcase-package-check.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-width3-transfer-identity-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "8d0746fe8e1cc43a5254a287f85d61f6affac1f452cc67b3bbba7f49b42b6bbd",
        "version": "v1"
      },
      "path": "reproduction/ising-width3-transfer-identity-v1",
      "purpose": "For each of the three columns, encode its vertical spin pattern as one of eight states s in {0,...,7}. Let v(s) count the disagreeing vertical bonds inside that column, including the wrap from row 3 back to row 1. Let h(s,t) be the Hamming distance between adjacent column stat...",
      "readme": "reproduction/ising-width3-transfer-identity-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width3-transfer-identity-v1",
      "status": "documented",
      "title": "A 3-row transfer matrix for every periodic length"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-width4-joint-density-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify_width4.py",
            "--max-length",
            "5",
            "--max-seconds",
            "120",
            "--output",
            "mathcase-package-check.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-width4-joint-density-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "a02929c99c7ebd4f4a0f27ad85bd34fda81ae736dc4eee59dcd777c5c55d01b4",
        "version": "v1"
      },
      "path": "reproduction/ising-width4-joint-density-v1",
      "purpose": "Status: a bounded exact computation and a transparent bijection argument. This is not Lean-verified and is not a new Ising result. For a periodic 4 by L square lattice, write each column as a four-bit state s in {0,1}^4. Let v(s) count disagreements around that column's vertic...",
      "readme": "reproduction/ising-width4-joint-density-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width4-joint-density-v1",
      "status": "documented",
      "title": "Width-four Ising transfer finite check"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "ising-width41-three-up-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/ising-width41-three-up-v1",
      "purpose": "This package extends the existing periodic three-row transfer screen to width 41. The exact transfer accounts for all 2^123 = 10,633,823,966,279,326,983,230,456,482,242,756,608 labeled spin",
      "readme": "reproduction/ising-width41-three-up-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width41-three-up-v1",
      "status": "documented",
      "title": "Periodic 3\u00d741 Ising finite cross-check"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Two exact finite 5-by-L periodic Ising tori with direct/transfer agreement and a damaged rejection; not a general theorem, thermodynamic-limit result, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-width5-joint-density-v1/check_width5.py",
          "--max-seconds",
          "180",
          "--output",
          "{output}/receipt.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker enumerates the fixed 5x3 and 5x4 tori and compares direct, transfer and damaged controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/ising-width5-joint-density-v1/receipt.json",
          "schema": "mathcase-ising-width5-joint-density-v1",
          "verification_command": [
            "python -I -B reproduction/ising-width5-joint-density-v1/check_width5.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license.",
          "readme": "reproduction/ising-width5-joint-density-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Exact direct enumeration and 32-state transfer are package-local"
          ],
          "runtime": "Python 3 standard library; no network or solver"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-width5-joint-density-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "check_width5.py",
            "--max-seconds",
            "180",
            "--output",
            "verification/mathcase-package-run/receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-width5-joint-density-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "c6373755ed5b19f59a38cef513c0a9cf9800a9944864f57038601f162eef0ab0",
        "version": "v1"
      },
      "path": "reproduction/ising-width5-joint-density-v1",
      "purpose": "Status: PASS, a bounded exact computation only. No network, external dependency, or Lean proof was used. checkwidth5.py compares two implementations of the joint histogram (disagreeing bonds, plus spins) on periodic 5-by-L square grids: Run from this folder with Python 3:",
      "readme": "reproduction/ising-width5-joint-density-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/ising-width5-joint-density-v1/receipt.json",
        "schema": "mathcase-ising-width5-joint-density-v1",
        "verification_command": [
          "python -I -B reproduction/ising-width5-joint-density-v1/check_width5.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-width5-joint-density-v1/check_width5.py --max-seconds 180 --output {output}/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width5-joint-density-v1",
      "status": "runnable",
      "title": "Periodic width-five Ising finite check"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "One exact finite 6x3 periodic Ising torus with direct/transfer/Gray-code agreement and a damaged transfer rejection; not a general theorem, thermodynamic-limit result, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-width6-joint-density-v1/check_width6.py",
          "--max-seconds",
          "180",
          "--output",
          "{output}/receipt.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker enumerates the fixed 6x3 torus and compares direct, transfer and Gray-code controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/ising-width6-joint-density-v1/independent-check-r2.json",
          "output_normalization": [
            "receipt",
            "timing_seconds.*"
          ],
          "schema": "mathcase-ising-6x3-joint-density-v1",
          "verification_command": [
            "python -I -B reproduction/ising-width6-joint-density-v1/check_width6.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license.",
          "readme": "reproduction/ising-width6-joint-density-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Exact direct enumeration, 64-state transfer and Gray-code cross-check are all package-local"
          ],
          "runtime": "Python 3 standard library; no network or solver"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-width6-joint-density-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "check_width6.py",
            "--max-seconds",
            "120",
            "--output",
            "verification/mathcase-package-run/receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-width6-joint-density-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "b16c42e16b3b3d8c3316cae18fa7617bcd05795246d021864fac1efd15f0bcef",
        "version": "v1"
      },
      "path": "reproduction/ising-width6-joint-density-v1",
      "purpose": "Status: PASSEXACTFINITECHECK for one periodic 6-by-3 square-lattice torus. The check enumerates all 262,144 labeled spin assignments and compares the exact joint histogram (number of disagreeing edges, number of + spins) using three implementations: 1. Explicitly count the 36...",
      "readme": "reproduction/ising-width6-joint-density-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/ising-width6-joint-density-v1/independent-check-r2.json",
        "output_normalization": [
          "receipt",
          "timing_seconds.*"
        ],
        "schema": "mathcase-ising-6x3-joint-density-v1",
        "verification_command": [
          "python -I -B reproduction/ising-width6-joint-density-v1/check_width6.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-width6-joint-density-v1/check_width6.py --max-seconds 180 --output {output}/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width6-joint-density-v1",
      "status": "runnable",
      "title": "Periodic 6x3 Ising exact finite check"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "One exact finite 7x3 periodic Ising histogram and fixed-up-spin profiles with a damaged transfer rejection; not a general Ising result, thermodynamic-limit claim, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-width7-joint-density-v1/check_width7x3.py",
          "--max-seconds",
          "180",
          "--output",
          "{output}/receipt.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker enumerates the fixed 7x3 torus and compares direct, transfer and damaged controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/ising-width7-joint-density-v1/receipt.json",
          "schema": "mathcase-ising-7x3-joint-density-v1",
          "verification_command": [
            "python -I -B reproduction/ising-width7-joint-density-v1/check_width7x3.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license.",
          "readme": "reproduction/ising-width7-joint-density-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Exact Gray-code enumeration and closed-walk transfer are package-local"
          ],
          "runtime": "Python 3 standard library; no network or solver"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ising-width7-joint-density-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "check_width7x3.py",
            "--max-seconds",
            "180",
            "--output",
            "verification/mathcase-package-run/receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ising-width7-joint-density-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "a48c305033c2d2547ce0af30745e0c58dca3464f06b5ad16a1882c46d86ca65a",
        "version": "v1"
      },
      "path": "reproduction/ising-width7-joint-density-v1",
      "purpose": "Status: PASSEXACTFINITECHECK for one periodic 7-by-3 square-lattice torus. The run enumerated all 2,097,152 labeled assignments in Gray-code order, updating the four bonds incident to each flipped spin. It independently computed the full joint histogram by summing closed walks...",
      "readme": "reproduction/ising-width7-joint-density-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/ising-width7-joint-density-v1/receipt.json",
        "schema": "mathcase-ising-7x3-joint-density-v1",
        "verification_command": [
          "python -I -B reproduction/ising-width7-joint-density-v1/check_width7x3.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-width7-joint-density-v1/check_width7x3.py --max-seconds 180 --output {output}/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width7-joint-density-v1",
      "status": "runnable",
      "title": "Periodic 7x3 Ising joint histogram"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "One exact finite 8x3 periodic Ising histogram and fixed-up profiles with a damaged transfer rejection; not a general Ising result, thermodynamic-limit claim, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-width8-joint-density-v1/check_width8x3.py",
          "--max-seconds",
          "180",
          "--output",
          "{output}/receipt.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker enumerates the fixed 8x3 torus and compares direct, transfer and damaged controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/ising-width8-joint-density-v1/receipt.json",
          "schema": "mathcase-ising-8x3-joint-density-v1",
          "verification_command": [
            "python -I -B reproduction/ising-width8-joint-density-v1/check_width8x3.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license.",
          "readme": "reproduction/ising-width8-joint-density-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Exact Gray-code enumeration and closed-walk transfer are package-local"
          ],
          "runtime": "Python 3 standard library; no network or solver"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "ising-width8-joint-density-v1",
      "live_checker": true,
      "package_contract": null,
      "path": "reproduction/ising-width8-joint-density-v1",
      "purpose": "This is an exact finite check for one periodic 8\u00d73 square-lattice torus. It enumerates all 2^24 = 16,777,216 labeled spin assignments in Gray-code order and independently computes the same joint histogram with a closed walk through the eight possible three-spin column states....",
      "readme": "reproduction/ising-width8-joint-density-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/ising-width8-joint-density-v1/receipt.json",
        "schema": "mathcase-ising-8x3-joint-density-v1",
        "verification_command": [
          "python -I -B reproduction/ising-width8-joint-density-v1/check_width8x3.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-width8-joint-density-v1/check_width8x3.py --max-seconds 180 --output {output}/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width8-joint-density-v1",
      "status": "runnable",
      "title": "Periodic 8\u00d73 Ising joint histogram"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "One exact finite 9x3 periodic Ising histogram and fixed-up profiles with a damaged transfer rejection; not a general Ising result, thermodynamic-limit claim, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ising-width9-joint-density-v1/check_width9x3.py",
          "--max-seconds",
          "180",
          "--output",
          "{output}/receipt.json"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker enumerates the fixed 9x3 torus and compares direct, transfer and damaged controls.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "subprocess",
          "native_receipt": "reproduction/ising-width9-joint-density-v1/receipt.json",
          "schema": "mathcase-ising-9x3-joint-density-v1",
          "verification_command": [
            "python -I -B reproduction/ising-width9-joint-density-v1/check_width9x3.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license.",
          "readme": "reproduction/ising-width9-joint-density-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [
            "Exact Gray-code enumeration and closed-walk transfer are package-local"
          ],
          "runtime": "Python 3 standard library; no network or solver"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "ising-width9-joint-density-v1",
      "live_checker": true,
      "package_contract": null,
      "path": "reproduction/ising-width9-joint-density-v1",
      "purpose": "This is an exact finite check for one periodic 9\u00d73 square-lattice torus. It enumerates all 2^27 = 134,217,728 labeled spin assignments in Gray-code order and independently computes the same joint histogram with a closed walk through the eight possible three-spin column states....",
      "readme": "reproduction/ising-width9-joint-density-v1/README.md",
      "receipt_format": {
        "kind": "subprocess",
        "native_receipt": "reproduction/ising-width9-joint-density-v1/receipt.json",
        "schema": "mathcase-ising-9x3-joint-density-v1",
        "verification_command": [
          "python -I -B reproduction/ising-width9-joint-density-v1/check_width9x3.py --max-seconds 180 --output PATH_TO_OUTPUT/receipt.json"
        ]
      },
      "replay_command": "reproduction/ising-width9-joint-density-v1/check_width9x3.py --max-seconds 180 --output {output}/receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ising-width9-joint-density-v1",
      "status": "runnable",
      "title": "Periodic 9\u00d73 Ising joint histogram"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Restricted antipodal 5D LP bound and integrality obstruction, with cited literature; not the global kissing-number bound, a 41-vector construction, novelty or priority claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/kissing-5d-antipodal-lp-v1/verify.py",
          "reproduction/kissing-5d-antipodal-lp-v1/antipodal-lp-receipt.json"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the package verifier checks the exact rational certificate, literature sources and preserved damaged control.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "package-replay",
          "native_receipt": "reproduction/kissing-5d-antipodal-lp-v1/antipodal-lp-receipt.json",
          "schema": "mathcase-5d-antipodal-lp-replay-v1",
          "verification_command": [
            "python -I -B reproduction/kissing-5d-antipodal-lp-v1/verify.py reproduction/kissing-5d-antipodal-lp-v1/antipodal-lp-receipt.json"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license; cited Boyvalenkov and Anstreicher sources remain authoritative.",
          "readme": "reproduction/kissing-5d-antipodal-lp-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "79b8d80730945e6368061b91e7ff1ef82e472833"
        },
        "toolchain": {
          "dependencies": [
            "No third-party runtime dependency; published literature certificate is replayed, not rederived from a global solver"
          ],
          "runtime": "Python 3.10+ exact Fraction verifier"
        }
      },
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay"
      ],
      "evidence_files": [],
      "id": "kissing-5d-antipodal-lp-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify.py",
            "antipodal-lp-receipt.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/kissing-5d-antipodal-lp-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "ee531cfd3c646e037469825814a745b4ccc3f06b752e5f39bed49842fd3396a6",
        "version": "v1"
      },
      "path": "reproduction/kissing-5d-antipodal-lp-v1",
      "purpose": "This public packet replays the exact rational antipodal linear-programming certificate used in the published 5D kissing-number literature. For an antipodal kissing configuration in R^5, the polynomial",
      "readme": "reproduction/kissing-5d-antipodal-lp-v1/README.md",
      "receipt_format": {
        "kind": "package-replay",
        "native_receipt": "reproduction/kissing-5d-antipodal-lp-v1/antipodal-lp-receipt.json",
        "schema": "mathcase-5d-antipodal-lp-replay-v1",
        "verification_command": [
          "python -I -B reproduction/kissing-5d-antipodal-lp-v1/verify.py reproduction/kissing-5d-antipodal-lp-v1/antipodal-lp-receipt.json"
        ]
      },
      "replay_command": "reproduction/kissing-5d-antipodal-lp-v1/verify.py reproduction/kissing-5d-antipodal-lp-v1/antipodal-lp-receipt.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/kissing-5d-antipodal-lp-v1",
      "status": "documented",
      "title": "5D antipodal kissing certificate replay"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "No single additional unit vector extends this fixed D5 configuration; not the unrestricted five-dimensional kissing number or a claim that tau(5)=40.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/kissing-5d-d5-local-max-v1/verify.py"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the verifier replays the pinned 40-vector D5 receipt.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "package-native",
          "native_receipt": "reproduction/kissing-5d-d5-local-max-v1/result.json",
          "schema": "mathcase-kissing-5d-d5-local-max-v1",
          "verification_command": [
            "python -I -B reproduction/kissing-5d-d5-local-max-v1/verify.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; cited spherical-code sources remain external context",
          "readme": "reproduction/kissing-5d-d5-local-max-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d1aea2f1124e60371a50265e739b740f03bcdbe"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.10+"
        }
      },
      "capability": "package-replay",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "source-replay"
      ],
      "evidence_files": [],
      "id": "kissing-5d-d5-local-max-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "verify.py",
            "result.json"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/kissing-5d-d5-local-max-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "c88ce3cd3a869b6835fe9ece868c1ffdd48e31e78314bc1fa105bfb70b758491",
        "version": "v1"
      },
      "path": "reproduction/kissing-5d-d5-local-max-v1",
      "purpose": "This public packet verifies the standard 40-point (D5) kissing configuration and proves, with exact inequalities, that no single additional unit vector can be appended to that particular configuration.",
      "readme": "reproduction/kissing-5d-d5-local-max-v1/README.md",
      "receipt_format": {
        "kind": "package-native",
        "native_receipt": "reproduction/kissing-5d-d5-local-max-v1/result.json",
        "schema": "mathcase-kissing-5d-d5-local-max-v1",
        "verification_command": [
          "python -I -B reproduction/kissing-5d-d5-local-max-v1/verify.py"
        ]
      },
      "replay_command": "reproduction/kissing-5d-d5-local-max-v1/verify.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/kissing-5d-d5-local-max-v1",
      "status": "documented",
      "title": "Five-dimensional kissing: exact D5 local-maximality audit"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "m15-m20-r2",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/m15-m20-r2",
      "purpose": "Public reproduction bundle, released 2026-11-18. This is the surviving 2026-11-17 refresh of the staged r2 package. The earlier 1,027-file inventory recorded in the 2026-11-14 handoff was overwritten; this released snapshot contains 1,036 files including its inventory. This pa...",
      "readme": "reproduction/m15-m20-r2/README.md",
      "receipt_format": {
        "extensions": [
          ".json",
          ".jsonl",
          ".md",
          ".sha256",
          ".tsv"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "python -I -B reproduction/m15-m20-r2/tools/serve_pinned_collatz_replay.py  # read the package README for required options",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/m15-m20-r2",
      "status": "documented",
      "title": "MathCase replay evidence package candidate (r2)"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "m20-public-source-replay-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/m20-public-source-replay-v1",
      "purpose": "This package is a documented, hash-bound replay of the historical M20 Lean source build and its 23 axiom-query groups. It is not a live MathCase checker and it does not claim a general Collatz theorem.",
      "readme": "reproduction/m20-public-source-replay-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/m20-public-source-replay-v1",
      "status": "documented",
      "title": "M20 public source replay"
    },
    {
      "capability": "explain-only",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "m20-source-replay-2026-11-18",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/m20-source-replay-2026-11-18",
      "purpose": "The pinned Lean 4.33.1 / Mathlib v4.33.1 source package was compiled twice in the sealed Docker image. Each phase started without any MathCase OLEAN output in the workspace, compiled the 229 shard inputs and 134 composition modules from source, and ran 23 axiom groups over 4,2...",
      "readme": "reproduction/m20-source-replay-2026-11-18/README.md",
      "receipt_format": {
        "extensions": [
          ".json",
          ".tsv",
          ".txt"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/m20-source-replay-2026-11-18",
      "status": "documented",
      "title": "M20 source-to-kernel replay \u2014 18 November 2026"
    },
    {
      "capability": "explain-only",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "m31-step34-crlf-binding-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/m31-step34-crlf-binding-v1",
      "purpose": "This record concerns a finite CPU census over 23,642,078 fixed odd representatives through accelerated step 34. The primary and independent arithmetic runs are recorded as successful; the original package then failed the text-hygiene gate because its Markdown protocol files us...",
      "readme": "reproduction/m31-step34-crlf-binding-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".bin",
          ".json",
          ".log",
          ".md",
          ".txt"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/m31-step34-crlf-binding-v1",
      "status": "documented",
      "title": "M31 step-34 run and preserved CRLF packaging failure"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "math-at-f2-surface-homology-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "homology.py"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/math-at-f2-surface-homology-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "1cbaf2cea8b50279a4889197a765d0a07ce6a2337ad654e97c5e1c14c2e95606",
        "version": "v1"
      },
      "path": "reproduction/math-at-f2-surface-homology-v1",
      "purpose": "This small standalone case computes simplicial homology over the two-element field F\u2082 for three explicit closed triangulated surfaces: the tetrahedral sphere, a periodic 3\u00d73 triangulation of the torus, and the six-vertex triangulation of the real projective plane. It forms the...",
      "readme": "reproduction/math-at-f2-surface-homology-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/math-at-f2-surface-homology-v1",
      "status": "documented",
      "title": "F2 homology of three triangulated surfaces"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "One exact 2x2 ordinary/Strassen multiplication example and pinned upstream file-identity record; not a matrix-exponent theorem replay or asymptotic claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/matrix-exponent-2x2-v1/verify_package.py"
        ],
        "evidence_class": [
          "exact-finite-computation",
          "source-replay",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the package verifier checks the pinned worked example and manifest.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "process-envelope",
          "schema": "mathcase-registered-replay-v1",
          "verification_command": [
            "python -I -B reproduction/matrix-exponent-2x2-v1/verify_package.py"
          ]
        },
        "source": {
          "license": "Upstream repository and paper terms remain authoritative; MathCase records a local bounded example and file-identity audit.",
          "readme": "reproduction/matrix-exponent-2x2-v1/README.md",
          "repository": "openai/math",
          "revision": "3344da59991ed94f9ba711217b29c1d760badfa6"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.10+"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "matrix-exponent-2x2-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "check_matrix_example.py"
          ],
          "runtime": "python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/matrix-exponent-2x2-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "ebf4c122541c3f5d6c938f5645c0e3a3fedf102b01aec631d6042ddab25770e3",
        "version": "v1"
      },
      "path": "reproduction/matrix-exponent-2x2-v1",
      "purpose": "Multiply the two matrices text A = [[1, 2], [3, 4]] B = [[5, 6], [7, 8]]",
      "readme": "reproduction/matrix-exponent-2x2-v1/README.md",
      "receipt_format": {
        "kind": "process-envelope",
        "schema": "mathcase-registered-replay-v1",
        "verification_command": [
          "python -I -B reproduction/matrix-exponent-2x2-v1/verify_package.py"
        ]
      },
      "replay_command": "reproduction/matrix-exponent-2x2-v1/verify_package.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/matrix-exponent-2x2-v1",
      "status": "runnable",
      "title": "Matrix multiplication: a small worked example"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "product/protocol"
      ],
      "evidence_files": [
        "reproduction/mcp-question-coverage-v1/audit-summary-1.9.0.json"
      ],
      "id": "mcp-question-coverage-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/mcp-question-coverage-v1",
      "purpose": "This packet is a saved, provider-free breadth audit of MathCase's hosted MCP surface. It is deliberately separate from the deterministic local 30-question front-door scoreboard. The frozen fixture covers 90 prompts sampled across all",
      "readme": "reproduction/mcp-question-coverage-v1/README.md",
      "receipt_format": {
        "extensions": [],
        "kind": "package-native-undisclosed",
        "verification": "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/mcp-question-coverage-v1",
      "status": "documented",
      "title": "90-question hosted breadth audit (1.9.0)"
    },
    {
      "capability": "explain-only",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation"
      ],
      "evidence_files": [],
      "id": "monomial-branch-intersections-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "intersections.py"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/monomial-branch-intersections-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "513a576fa246ff6d87dfaec655317a4dd11b4fbad145fd70d2168aad30549805",
        "version": "v1"
      },
      "path": "reproduction/monomial-branch-intersections-v1",
      "purpose": "This package checks a classical exact formula for intersections of two binomial plane curves over small prime fields. The equations in the family need not be irreducible individually; any shared component is identified explicitly and is not assigned a finite local intersection...",
      "readme": "reproduction/monomial-branch-intersections-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/monomial-branch-intersections-v1",
      "status": "documented",
      "title": "Local intersection multiplicities of binomial plane curves"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Saved public Lean source replay for the prime-divisibility parent and square-root-of-two child; no fresh Lean/Mathlib compile in this adapter.",
        "claim_class": "bounded_computation",
        "command": [
          "saved-native-replay",
          "reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the adapter replays the pinned native receipt and its recorded source, dependency and negative-control bindings.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "package-native",
          "native_receipt": "reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json",
          "schema": "mathcase-public-prime-sqrt2-source-replay-v1",
          "verification_command": [
            "python -I -B reproduction/prime-sqrt2-source-replay-v1/verify_prime_sqrt2.py --mathlib PATH_TO_PINNED_MATHLIB --output PATH_TO_RECEIPT --stage-timeout 600"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; the pinned Lean/Mathlib sources and upstream terms remain authoritative.",
          "readme": "reproduction/prime-sqrt2-source-replay-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "6a02240b7c04a603a0d7c830fa84856ed8057f7a"
        },
        "toolchain": {
          "dependencies": [
            "Pinned Mathlib 0df444a360eaa60ab8c11dca51a86af692955474 (recorded; no fresh compile in this adapter)"
          ],
          "runtime": "Recorded Lean 4.33.1; Python 3.10+ adapter"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "prime-sqrt2-source-replay-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/prime-sqrt2-source-replay-v1",
      "purpose": "The runner compiles the pinned prime-divisibility parent source and then the square-root-of-two child source, in a fresh temporary directory against official Mathlib 4.33.1. It checks the exact parent and child target declarations, prints their axioms, and requires Lean to rej...",
      "readme": "reproduction/prime-sqrt2-source-replay-v1/README.md",
      "receipt_format": {
        "kind": "package-native",
        "native_receipt": "reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json",
        "schema": "mathcase-public-prime-sqrt2-source-replay-v1",
        "verification_command": [
          "python -I -B reproduction/prime-sqrt2-source-replay-v1/verify_prime_sqrt2.py --mathlib PATH_TO_PINNED_MATHLIB --output PATH_TO_RECEIPT --stage-timeout 600"
        ]
      },
      "replay_command": "saved-native-replay reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/prime-sqrt2-source-replay-v1",
      "status": "runnable",
      "title": "Replay the public prime lemma and its square-root-of-two child"
    },
    {
      "bridge": {
        "check_class": "historical_saved_receipt",
        "claim_boundary": "Finite corrected graph6 and recorded Lean rows establish the stated 42-vertex witness check for R(5,5) >= 43; no fresh Lean theorem build, independent review, or exact Ramsey-number claim.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ramsey-r55-lean-v1/graph6-interoperability/check_exoo42_graph6.py",
          "reproduction/ramsey-r55-lean-v1/graph6-interoperability/exoo42.g6",
          "--lean-source",
          "reproduction/ramsey-r55-lean-v1/MathCase/Ramsey/R55/FoundationV4.lean"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker compares the corrected standard graph6 witness with all 42 Lean adjacency rows and enumerates every 5-set.",
          "type": "object"
        },
        "receipt_format": {
          "evidence_paths": [
            "reproduction/ramsey-r55-lean-v1/evidence/public-evidence.json",
            "reproduction/ramsey-r55-lean-v1/receipts/composition/RUN_RECEIPT.json"
          ],
          "kind": "process-envelope",
          "schema": "mathcase-r55-exoo42-graph6-v1",
          "verification_command": [
            "python -I -B reproduction/ramsey-r55-lean-v1/graph6-interoperability/check_exoo42_graph6.py reproduction/ramsey-r55-lean-v1/graph6-interoperability/exoo42.g6 --lean-source reproduction/ramsey-r55-lean-v1/MathCase/Ramsey/R55/FoundationV4.lean"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; Lean/Mathlib and graph6 format terms remain authoritative.",
          "readme": "reproduction/ramsey-r55-lean-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "de78adeac5ea52ad9b307b2b3ff27fdb7ae9a190"
        },
        "toolchain": {
          "dependencies": [],
          "recorded_lean": "Lean 4.33.1 with the package-pinned Mathlib lock",
          "runtime": "Python 3.10+ for the graph6 checker"
        }
      },
      "capability": "top-level-check",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ramsey-r55-lean-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python",
          "version": "3.10+"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ramsey-r55-lean-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "8074dd448e9f77a011b7f348de91514c3137e3d45d2a9e3cedd0f1e21d0ccf1e",
        "version": "v1"
      },
      "path": "reproduction/ramsey-r55-lean-v1",
      "purpose": "A known 42-vertex graph has no 5-clique, and its complement has no 5-clique. This formalizes the established lower bound R(5,5) \u2265 43; it is not a new construction and does not determine the Ramsey number. The exact target is \u2203 G : SimpleGraph (Fin 42), G.CliqueFree 5 \u2227 (G\u1d9c).Cl...",
      "readme": "reproduction/ramsey-r55-lean-v1/README.md",
      "receipt_format": {
        "evidence_paths": [
          "reproduction/ramsey-r55-lean-v1/evidence/public-evidence.json",
          "reproduction/ramsey-r55-lean-v1/receipts/composition/RUN_RECEIPT.json"
        ],
        "kind": "process-envelope",
        "schema": "mathcase-r55-exoo42-graph6-v1",
        "verification_command": [
          "python -I -B reproduction/ramsey-r55-lean-v1/graph6-interoperability/check_exoo42_graph6.py reproduction/ramsey-r55-lean-v1/graph6-interoperability/exoo42.g6 --lean-source reproduction/ramsey-r55-lean-v1/MathCase/Ramsey/R55/FoundationV4.lean"
        ]
      },
      "replay_command": "reproduction/ramsey-r55-lean-v1/graph6-interoperability/check_exoo42_graph6.py reproduction/ramsey-r55-lean-v1/graph6-interoperability/exoo42.g6 --lean-source reproduction/ramsey-r55-lean-v1/MathCase/Ramsey/R55/FoundationV4.lean",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ramsey-r55-lean-v1",
      "status": "runnable",
      "title": "A Lean-checked finite witness for R(5,5) \u2265 43"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ramsey-r66-lean-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-B",
            "replay_r66.py",
            "--verify-recorded"
          ],
          "runtime": "Python",
          "version": "3.11+"
        },
        "claim_scope": "lean_kernel_checked",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ramsey-r66-lean-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "b98803f4e0d9c63ade00c6f23d595e63dd379b44e901ec40a4965e7b596a1eb0",
        "version": "v1"
      },
      "path": "reproduction/ramsey-r66-lean-v1",
      "purpose": "Plain result: Lean checked a concrete graph on 101 vertices with no six mutually connected vertices and no six mutually disconnected vertices. This reproduces the known lower bound R(6,6) \u2265 102; it is not a new bound and it",
      "readme": "reproduction/ramsey-r66-lean-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ramsey-r66-lean-v1",
      "status": "documented",
      "title": "A Lean-checked witness for R(6,6) \u2265 102"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Finite 101-vertex Paley certificate with no monochromatic K6; not the exact value of R(6,6), a global Ramsey proof, or a fresh Lean theorem build.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/ramsey-r66-paley101-v1/verify_paley101_independent.py",
          "reproduction/ramsey-r66-paley101-v1/graph-certificate.json",
          "--out-dir",
          "{output}/run"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the verifier checks the pinned 101-vertex certificate and searches both the Paley graph and its complement.",
          "type": "object"
        },
        "receipt_format": {
          "kind": "process-envelope",
          "native_receipt": "reproduction/ramsey-r66-paley101-v1/runs/2026-11-24/receipt.json",
          "schema": "mathcase-r66-paley101-v1",
          "verification_command": [
            "python -I -B reproduction/ramsey-r66-paley101-v1/verify_paley101_independent.py reproduction/ramsey-r66-paley101-v1/graph-certificate.json --out-dir <fresh-output>/run"
          ]
        },
        "source": {
          "license": "MathCase package terms apply to the copied verifier; the cited Pages evidence and upstream graph provenance remain authoritative.",
          "readme": "reproduction/ramsey-r66-paley101-v1/README.md",
          "repository": "DarthCeltic/DarthCeltic.github.io",
          "revision": "558625c51c3a083826681222728ae0b296906da7"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.10+"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "ramsey-r66-paley101-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "verify_paley101_independent.py",
            "graph-certificate.json",
            "--out-dir",
            "verification/mathcase-package-run"
          ],
          "runtime": "python",
          "version": "3.11+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "independently_recomputed",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/ramsey-r66-paley101-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "b3b4f041da5ec0feccd40304f5d42112ff42cbd2be2c21e4c2d793df0f2f755e",
        "version": "v1"
      },
      "path": "reproduction/ramsey-r66-paley101-v1",
      "purpose": "The vertices are integers modulo 101. Two vertices are joined when their difference is a nonzero quadratic residue. The verifier searches both this graph and its complement. An exhaustive search with no six-clique in either graph establishes the known lower bound R(6,6) \u2265 102....",
      "readme": "reproduction/ramsey-r66-paley101-v1/README.md",
      "receipt_format": {
        "kind": "process-envelope",
        "native_receipt": "reproduction/ramsey-r66-paley101-v1/runs/2026-11-24/receipt.json",
        "schema": "mathcase-r66-paley101-v1",
        "verification_command": [
          "python -I -B reproduction/ramsey-r66-paley101-v1/verify_paley101_independent.py reproduction/ramsey-r66-paley101-v1/graph-certificate.json --out-dir <fresh-output>/run"
        ]
      },
      "replay_command": "reproduction/ramsey-r66-paley101-v1/verify_paley101_independent.py reproduction/ramsey-r66-paley101-v1/graph-certificate.json --out-dir {output}/run",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/ramsey-r66-paley101-v1",
      "status": "runnable",
      "title": "Paley graph on 101 vertices"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned source-byte and statement audit; no proof compilation or independent Riemann Hypothesis verification.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/riemann-source-audit-v1/check_sources.py"
        ],
        "evidence_class": [
          "lean/formal-check",
          "source-replay",
          "bounded-search",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker fetches four commit-pinned source files and compares their bytes.",
          "type": "object"
        },
        "receipt_format": {
          "evidence_path": "reproduction/riemann-source-audit-v1/source-check.json",
          "kind": "package-evidence-json",
          "native_receipt": null,
          "schema": "mathcase-riemann-source-audit-v1",
          "verification_command": [
            "python -I -B reproduction/riemann-source-audit-v1/check_sources.py"
          ]
        },
        "source": {
          "license": "Apache-2.0 repository license where marked; package README governs upstream source handling",
          "readme": "reproduction/riemann-source-audit-v1/README.md",
          "repository": "DarthCeltic/MathCase",
          "revision": "4d554ebf"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.11+"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [
        "reproduction/riemann-source-audit-v1/source-check.json"
      ],
      "id": "riemann-source-audit-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "check_sources.py"
          ],
          "runtime": "Python + pinned HTTPS source fetches",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/riemann-source-audit-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "27b5029a3c025f1353592949920ed5333391690c26ac6cafd51129c5ca71f05c",
        "version": "v1"
      },
      "path": "reproduction/riemann-source-audit-v1",
      "purpose": "Every nontrivial zero of the Riemann zeta function has real part one half. Levent Alp\u00f6ge announced a Claude-assisted proof on November 20, 2026. The Lean FRO and Mathlib Initiative published their verification the next day. The community checked both the formal statement's cor...",
      "readme": "reproduction/riemann-source-audit-v1/README.md",
      "receipt_format": {
        "evidence_path": "reproduction/riemann-source-audit-v1/source-check.json",
        "kind": "package-evidence-json",
        "native_receipt": null,
        "schema": "mathcase-riemann-source-audit-v1",
        "verification_command": [
          "python -I -B reproduction/riemann-source-audit-v1/check_sources.py"
        ]
      },
      "replay_command": "reproduction/riemann-source-audit-v1/check_sources.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/riemann-source-audit-v1",
      "status": "runnable",
      "title": "Riemann Hypothesis: inspect an external proof"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay"
      ],
      "evidence_files": [],
      "id": "snf-method-audit-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/snf-method-audit-v1",
      "purpose": "The public surface-homology package computes integer Smith factors with Euclidean row and column moves. This small audit compares that reducer with a separate exact calculation on 130 deterministic integer matrices: four fixed controls plus 126 seeded cases (18 for each of sev...",
      "readme": "reproduction/snf-method-audit-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/snf-method-audit-v1",
      "status": "documented",
      "title": "Bounded Smith-normal-form method audit"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "product/protocol"
      ],
      "evidence_files": [],
      "id": "visitor-board-lean-check-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python standard library",
          "version": "3.10+; saved Lean 4.33.1 receipts only; no Lean or network invoked"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/visitor-board-lean-check-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "6a5f10bc15302bacc9b4a774011d0564996aad013ab6431ba187c205432ba9ef",
        "version": "v1"
      },
      "path": "reproduction/visitor-board-lean-check-v1",
      "purpose": "These packets came from the visitor board in Chrome and were replayed with Lean 4.33.1. The first preserves the statement (2 + 2 : Nat) = 4. The second preserves the proposition Lean actually accepted, \u00ac ((2 + 3 : Nat) = 6), along with the original claim and the board's interp...",
      "readme": "reproduction/visitor-board-lean-check-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/visitor-board-lean-check-v1",
      "status": "documented",
      "title": "Replay a Lean check downloaded from the MathCase board"
    },
    {
      "bridge": {
        "check_class": "independently_recomputed",
        "claim_boundary": "Pinned package-file and source-manifest audit plus a 2-by-2 worked example; no independent VP versus VNP proof.",
        "claim_class": "bounded_computation",
        "command": [
          "reproduction/vp-vnp-source-audit-v1/verify_manifest.py"
        ],
        "evidence_class": [
          "lean/formal-check",
          "exact-finite-computation",
          "source-replay",
          "bounded-search",
          "product/protocol"
        ],
        "input_schema": {
          "additionalProperties": false,
          "description": "No user inputs: the checker verifies the pinned package manifest and worked example.",
          "type": "object"
        },
        "receipt_format": {
          "native_receipt": "reproduction/vp-vnp-source-audit-v1/source-audit-receipt.json",
          "schema": "mathcase-vp-vnp-pinned-source-audit-v1",
          "verification_command": [
            "python -I -B reproduction/vp-vnp-source-audit-v1/verify_manifest.py"
          ]
        },
        "source": {
          "license": "Package README and upstream repository terms govern source handling; MathCase checks pinned bytes only",
          "readme": "reproduction/vp-vnp-source-audit-v1/README.md",
          "repository": "anthropics/formal-math",
          "revision": "11b6c7e3c927df2658f513b6b68ea7f8929c62c5"
        },
        "toolchain": {
          "dependencies": [],
          "runtime": "Python 3.11+"
        }
      },
      "capability": "top-level-check",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "vp-vnp-source-audit-v1",
      "live_checker": true,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "-I",
            "-B",
            "mathcase-package-check.py"
          ],
          "runtime": "Python + pinned HTTPS source fetch",
          "version": "Python 3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/vp-vnp-source-audit-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "c0b6b7e6f0016d6734d92a14d68b881df46e150ccbcb14cde5dcbaf4aa0566f0",
        "version": "v1"
      },
      "path": "reproduction/vp-vnp-source-audit-v1",
      "purpose": "Take the 2 by 2 matrix whose entries are all 1. Its permanent counts the two ways to match each row with a different column, so the answer is 1\u00d71 + 1\u00d71 = 2. The determinant subtracts one matching, so it is 1\u00d71 \u2212 1\u00d71 = 0. This is a worked example, not a proof of the large resul...",
      "readme": "reproduction/vp-vnp-source-audit-v1/README.md",
      "receipt_format": {
        "native_receipt": "reproduction/vp-vnp-source-audit-v1/source-audit-receipt.json",
        "schema": "mathcase-vp-vnp-pinned-source-audit-v1",
        "verification_command": [
          "python -I -B reproduction/vp-vnp-source-audit-v1/verify_manifest.py"
        ]
      },
      "replay_command": "reproduction/vp-vnp-source-audit-v1/verify_manifest.py",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/vp-vnp-source-audit-v1",
      "status": "runnable",
      "title": "VP versus VNP: a small calculation, then an un-replayed proof"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "exact-finite-computation",
        "bounded-search"
      ],
      "evidence_files": [
        "reproduction/weak-schur-5-candidate-checker-v1/adaptive-run.json"
      ],
      "id": "weak-schur-5-candidate-checker-v1",
      "live_checker": false,
      "package_contract": {
        "checker": {
          "command": [
            "python",
            "mathcase-package-check.py"
          ],
          "runtime": "python",
          "version": "3.10+"
        },
        "claim_scope": "bounded_computation",
        "evidence_class": "historical_saved_receipt",
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
        "path": "reproduction/weak-schur-5-candidate-checker-v1/mathcase-package.json",
        "schema": "mathcase-package-v1",
        "sha256": "c09716e9cd20dcaad3baf4f1ba703625965c601482681a1e33a4fa19abf00974",
        "version": "v1"
      },
      "path": "reproduction/weak-schur-5-candidate-checker-v1",
      "purpose": "Use this small offline checker to test your own proposed five-color assignment of the numbers 1 through 208. It checks every pair of distinct addends a < b with a + b <= 208; a violation is a same-color triple a, b, a+b. Python 3.10+ is enough; there are no third-party package...",
      "readme": "reproduction/weak-schur-5-candidate-checker-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/weak-schur-5-candidate-checker-v1",
      "status": "documented",
      "title": "Check a proposed 208-number coloring"
    },
    {
      "capability": "package-replay",
      "check_class": "historical_saved_receipt",
      "claim_class": "bounded_computation",
      "evidence_class": [
        "lean/formal-check",
        "exact-finite-computation",
        "source-replay",
        "bounded-search"
      ],
      "evidence_files": [],
      "id": "weak-schur-positive-anchors-v1",
      "live_checker": false,
      "package_contract": null,
      "path": "reproduction/weak-schur-positive-anchors-v1",
      "purpose": "This package studies a bounded question about the published five-color Rowley partition of 1..207: if all old members of two chosen color classes keep their old colors, can every other value and 208 still use any of the five colors, including additions to the anchored classes?...",
      "readme": "reproduction/weak-schur-positive-anchors-v1/README.md",
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "package-native",
        "verification": "Use the package README and its pinned checker; the shared adapter does not infer this schema."
      },
      "replay_command": "See the package README; no single default replay command is inferred.",
      "source_url": "https://github.com/DarthCeltic/MathCase/tree/formal-papers-audit-v1/reproduction/weak-schur-positive-anchors-v1",
      "status": "documented",
      "title": "Positive anchors for two old Weak Schur color classes"
    },
    {
      "capability": "live-connector",
      "category": "number theory",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check egyptian-fractions --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "denominators": [
          "40",
          "2094",
          "6575160"
        ],
        "n": "157"
      },
      "id": "egyptian-fractions",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/fractions.py",
      "purpose": "Exact equality for one supplied 4/n unit-fraction identity under the stated denominator scope.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/fractions.py",
      "status": "connector-only",
      "title": "Check a unit-fraction identity"
    },
    {
      "capability": "live-connector",
      "category": "geometry",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check right-triangle-midpoint --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "A": [
          0,
          0
        ],
        "B": [
          1,
          0
        ],
        "C": [
          0,
          2
        ]
      },
      "id": "right-triangle-midpoint",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/midpoint.py",
      "purpose": "Exact integer-coordinate check for the midpoint relation under the right-triangle assumptions.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/midpoint.py",
      "status": "connector-only",
      "title": "Check a right triangle's midpoint"
    },
    {
      "capability": "live-connector",
      "category": "arithmetic",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check rational-arithmetic --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "claim": "(7/12 + 5/18) * 36 = 31"
      },
      "id": "rational-arithmetic",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/receipt_tools.py",
      "purpose": "Exact equality of a closed rational expression; no Lean or provider process is started by this connector.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/receipt_tools.py",
      "status": "connector-only",
      "title": "Check an exact rational equality"
    },
    {
      "capability": "live-connector",
      "category": "formal arithmetic",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check linear-integer-implication --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "conclusion": {
          "coefficients": {
            "x": 2,
            "y": -2
          },
          "constant": 0,
          "relation": "<=",
          "type": "affine_integer_inequality"
        },
        "kind": "universally_quantified_affine_integer_inequality",
        "premises": [
          {
            "coefficients": {
              "x": 1,
              "y": -1
            },
            "constant": 0,
            "relation": "<=",
            "type": "affine_integer_inequality"
          }
        ],
        "variables": [
          {
            "lower": 0,
            "name": "x",
            "type": "Int",
            "upper": 10
          },
          {
            "lower": 0,
            "name": "y",
            "type": "Int",
            "upper": 10
          }
        ]
      },
      "id": "linear-integer-implication",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/linear_smt.py",
      "purpose": "Bounded typed integer-inequality check with satisfiable premises and an explicit counterexample when false.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/linear_smt.py",
      "status": "connector-only",
      "title": "Prove an integer linear implication or find a counterexample"
    },
    {
      "capability": "live-connector",
      "category": "everyday arithmetic",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check kit-order --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "kits_per_pack": 18,
        "loss_assumption": "fixed-per-pack",
        "on_hand_kits": 9,
        "target_kits": 120,
        "unusable_per_pack": 3
      },
      "id": "kit-order",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/kit_order.py",
      "purpose": "Exact finite pack-order calculation under the stated usable-yield assumptions.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/kit_order.py",
      "status": "connector-only",
      "title": "Find the minimum whole-pack order for usable kits"
    },
    {
      "capability": "live-connector",
      "category": "probability",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check finite-binomial-probability --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "expected_denominator": "8",
        "expected_numerator": "3",
        "k": 2,
        "n": 4
      },
      "id": "finite-binomial-probability",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/probability.py",
      "purpose": "Exact C(n,k)/2^n probability for independent fair Bernoulli trials; not an empirical-frequency claim.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/probability.py",
      "status": "connector-only",
      "title": "Check an exact fair-trial probability"
    },
    {
      "capability": "live-connector",
      "category": "calculus",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check polynomial-derivative --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "coefficients": [
          1,
          0,
          1
        ],
        "expected": {
          "denominator": 1,
          "numerator": 4
        },
        "x": {
          "denominator": 1,
          "numerator": 2
        }
      },
      "id": "polynomial-derivative",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/calculus.py",
      "purpose": "Exact derivative of a finite integer-coefficient polynomial at a rational point.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/calculus.py",
      "status": "connector-only",
      "title": "Check an exact derivative of a polynomial"
    },
    {
      "capability": "live-connector",
      "category": "physical model",
      "check_class": "independently_recomputed",
      "claim_class": "bounded_computation",
      "cli_command": "python -B scripts/mathcase_case_cli.py check orbital-escape-speed-squared --inputs-file case-inputs.json",
      "evidence_class": [
        "exact-finite-computation",
        "connector-receipt"
      ],
      "example_input": {
        "expected_denominator": "35",
        "expected_numerator": "3986004418",
        "mu_m3_s2": "398600441800000",
        "radius_m": "7000000"
      },
      "id": "orbital-escape-speed-squared",
      "kind": "connector-only",
      "live_checker": true,
      "path": "mathcase/connect/orbital.py",
      "purpose": "Exact v^2 = 2 mu/r calculation in SI units under a stated two-body model; not a measured trajectory prediction.",
      "readme": null,
      "receipt_format": {
        "extensions": [
          ".json"
        ],
        "kind": "connector-native",
        "verification": "Run the bounded shared checker, then replay its returned native receipt."
      },
      "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
      "source_url": "https://github.com/DarthCeltic/MathCase/blob/formal-papers-audit-v1/mathcase/connect/orbital.py",
      "status": "connector-only",
      "title": "Check a units-aware orbital model relation"
    }
  ],
  "registry_schema": "mathcase-case-registry-v1",
  "registry_sha256": "5e10d39d0f7b9c409721da11d790ce895759817153d18321b18efb342db4d438",
  "schema": "mathcase-visitor-case-index-v1",
  "source_revision": "formal-papers-audit-v1"
};
