# Plan: ticket-033

Close all 4 non-closed `outputSchema` definitions and nested bare `{"type": "object"}` properties across all 7 operations in `operations/dockuri.json` for `wellmanifest/docs`, and add recursive `_assert_closed_schema` validation and `completion` exact-key assertions in `docs/standard/tests/test_dockuri_manifest.py`. Zero edits to runtime `.py` files.
