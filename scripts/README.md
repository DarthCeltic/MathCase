# Script index

This directory contains the reproducibility scripts used by the source and
the public case records. The versioned Egyptian-fraction campaign is frozen:
the manifests cite these exact files, so they are not renamed or regenerated.

## Offline proof navigation

[Build and query a local index](proof_navigation/README.md), update a source
from a complete manifest and inspect earlier editions. Suggestions carry
no proof credit.

## Egyptian-fraction campaign (frozen)

Each row is an export, extension, verifier and test family. The search module
listed beside it is the pinned range helper used by that export.

| Version | Export | Extension | Verifier | Test | Search helper |
| --- | --- | --- | --- | --- | --- |
| v2 | `export_egyptian_fraction_witness_stream_v2.py` | — | `verify_egyptian_fraction_witness_stream_v2.py` | `test_verify_egyptian_fraction_witness_stream_v2.py` | `search_egyptian_fraction_n1mod12_range_v3.py` |
| v3 | `export_egyptian_fraction_witness_stream_v3.py` | — | `verify_egyptian_fraction_witness_stream_v3.py` | `test_verify_egyptian_fraction_witness_stream_v3.py` | `search_egyptian_fraction_n1mod12_range_v4.py` |
| v4 | `export_egyptian_fraction_witness_stream_v4.py` | — | `verify_egyptian_fraction_witness_stream_v4.py` | `test_verify_egyptian_fraction_witness_stream_v4.py` | `search_egyptian_fraction_n1mod12_range_v5.py` |
| v5 | `export_egyptian_fraction_witness_stream_v5.py` | — | `verify_egyptian_fraction_witness_stream_v5.py` | `test_verify_egyptian_fraction_witness_stream_v5.py` | `search_egyptian_fraction_n1mod12_range_v6.py` |
| v6 | `export_egyptian_fraction_witness_stream_v6.py` | — | `verify_egyptian_fraction_witness_stream_v6.py` | `test_verify_egyptian_fraction_witness_stream_v6.py` | `search_egyptian_fraction_n1mod12_range_v7.py` |
| v7 | `export_egyptian_fraction_witness_stream_v7.py` | `extend_egyptian_fraction_witness_stream_v6.py` | `verify_egyptian_fraction_witness_stream_v7.py` | `test_verify_egyptian_fraction_witness_stream_v7.py` | `search_egyptian_fraction_n1mod12_range_v8.py` |
| v8 | `export_egyptian_fraction_witness_stream_v8.py` | `extend_egyptian_fraction_witness_stream_v7.py` | `verify_egyptian_fraction_witness_stream_v8.py` | `test_verify_egyptian_fraction_witness_stream_v8.py` | `search_egyptian_fraction_n1mod12_range_v9.py` |
| v9 | `export_egyptian_fraction_witness_stream_v9.py` | `extend_egyptian_fraction_witness_stream_v8.py` | `verify_egyptian_fraction_witness_stream_v9.py` | `test_verify_egyptian_fraction_witness_stream_v9.py` | `search_egyptian_fraction_n1mod12_range_v10.py` |

The current campaign endpoint is **v9**. New work belongs in a new versioned
file and manifest; the frozen v2–v9 files remain available for exact replay.

## Current, non-versioned tools

`build_case_registry.py`, the plain-question
scoreboard, the parity walk, and the public case-desk launchers are current
release tooling. Run their `--check` or documented test command before a
release; do not infer a research claim from a tool name alone.
