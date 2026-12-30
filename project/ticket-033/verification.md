# Verification: ticket-033

- `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s docs/standard/tests -p test_dockuri_manifest.py -v`: `Ran 2 tests in 0.367s OK` (zero skips, recursive `_assert_closed_schema` over all 7 operations, exact-key assertions for `completion`).
- CoTutorial `29eb3cb` `_classify_output_schema` over `operations/dockuri.json`: `TOTAL: 7 NON_CLOSED: []`.
- `PYTHONDONTWRITEBYTECODE=1 ruff check docs/standard/tests/test_dockuri_manifest.py`: `All checks passed!`.
- `PYTHONDONTWRITEBYTECODE=1 ./project/governance-check.sh`: `GOV-PASS: passed (0 errors, 0 warnings)`.
- Secret/host-path leak scan: `LEAK_HITS: []`; zero edits to `docs/standard/*.py`; `grants_execution_authority: false`.
