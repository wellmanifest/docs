"""Zero-skip conformance and live-invocation tests for operations/dockuri.json."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = ROOT / "operations" / "dockuri.json"


def _load_strict(path: Path) -> dict[str, Any]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def _load_module_from_path(rel_path: str):
    path = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(f"docs_manifest_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class DocsDockuriManifestTests(unittest.TestCase):
    def test_manifest_is_closed_pure_and_non_authoritative(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        self.assertEqual(manifest["schema"], "wellmanifest.dockuri/manifest/v1")
        self.assertEqual(manifest["app"], "wellmanifest-docs")
        self.assertEqual(manifest["repository"], "https://github.com/wellmanifest/docs")
        self.assertEqual(manifest["authority"], "catalog_only_no_execution_grant")
        self.assertIs(manifest["grants_execution_authority"], False)

        ops = manifest["operations"]
        self.assertEqual(len(ops), 7)
        ids = [op["id"] for op in ops]
        uris = [op["uri"] for op in ops]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(uris), len(set(uris)))

        for op in ops:
            self.assertTrue(op["uri"].startswith("proc://wellmanifest-docs/"), op["uri"])
            self.assertTrue(op["uri"].endswith("/v1"), op["uri"])
            self.assertTrue(op["effects"], op["id"])
            self.assertTrue(set(op["effects"]).issubset({"pure", "read"}), op["effects"])
            self.assertEqual(op["inputSchema"]["type"], "object")
            self.assertIs(op["inputSchema"]["additionalProperties"], False)
            self._assert_closed_schema(op["outputSchema"], f"{op['id']}.outputSchema")

        by_id = {op["id"]: op for op in ops}

        fleet_out = by_id["check_docs_fleet"]["outputSchema"]
        self.assertEqual(fleet_out["type"], "object")
        self.assertIs(fleet_out["additionalProperties"], False)
        self.assertEqual(
            set(fleet_out["required"]),
            {
                "ok",
                "coverage",
                "discovery",
                "namespaces",
                "namespace_counts",
                "repositories_checked",
                "unique_repositories_checked",
                "duplicates",
                "findings",
                "skipped",
                "reports",
            },
        )

        readiness_out = by_id["build_docs_readiness_receipt"]["outputSchema"]
        self.assertEqual(readiness_out["type"], "object")
        self.assertIs(readiness_out["additionalProperties"], False)
        self.assertEqual(
            readiness_out["properties"]["schema"]["const"],
            "wellmanifest.docs/readiness/v1",
        )

    def _assert_closed_schema(self, schema: object, path: str) -> None:
        self.assertIsInstance(schema, dict, path)
        assert isinstance(schema, dict)
        self.assertTrue(schema, path)
        if "const" in schema:
            return
        if "enum" in schema:
            self.assertIsInstance(schema["enum"], list, path)
            self.assertTrue(schema["enum"], path)
            return
        for kw in ("anyOf", "oneOf"):
            if kw in schema:
                self.assertIsInstance(schema[kw], list, path)
                self.assertTrue(schema[kw], path)
                for idx, branch in enumerate(schema[kw]):
                    self._assert_closed_schema(branch, f"{path}.{kw}[{idx}]")
                return
        schema_type = schema.get("type")
        if isinstance(schema_type, list):
            self.assertTrue(schema_type, path)
            self.assertTrue(all(isinstance(item, str) and item for item in schema_type), path)
            return
        self.assertIsInstance(schema_type, str, path)
        if schema_type == "object":
            additional = schema.get("additionalProperties")
            self.assertNotIsInstance(additional, type(None), path)
            self.assertIsNot(additional, True, path)
            if "properties" in schema:
                self.assertIs(additional, False, path)
                for key, value in schema["properties"].items():
                    self._assert_closed_schema(value, f"{path}.properties.{key}")
            else:
                self._assert_closed_schema(additional, f"{path}.additionalProperties")
        elif schema_type == "array":
            if "prefixItems" in schema:
                self.assertIsInstance(schema["prefixItems"], list, path)
                for idx, item in enumerate(schema["prefixItems"]):
                    self._assert_closed_schema(item, f"{path}.prefixItems[{idx}]")
            self.assertIn("items", schema, path)
            self._assert_closed_schema(schema["items"], f"{path}.items")
        else:
            self.assertIn(schema_type, {"string", "integer", "number", "boolean", "null"}, path)

    def test_runtime_refs_resolve_and_invoke_all_seven_operations(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        by_id = {op["id"]: op for op in manifest["operations"]}
        resolved: dict[str, Any] = {}
        loaded_modules: dict[str, Any] = {}
        for op in manifest["operations"]:
            rel_path, symbol = op["runtimeRef"].split(":", 1)
            self.assertTrue(rel_path.startswith("docs/standard/"), rel_path)
            self.assertTrue((ROOT / rel_path).is_file(), rel_path)
            if rel_path not in loaded_modules:
                loaded_modules[rel_path] = _load_module_from_path(rel_path)
            fn = getattr(loaded_modules[rel_path], symbol)
            self.assertTrue(callable(fn), op["runtimeRef"])
            resolved[op["id"]] = fn

        rev = "a" * 40

        # 1. check_docs_repository
        repo_res = resolved["check_docs_repository"](ROOT, rev)
        self.assertTrue(
            set(by_id["check_docs_repository"]["outputSchema"]["required"]) <= set(repo_res.keys())
        )
        self.assertEqual(repo_res["repository"], "wellmanifest/docs")
        self.assertIsInstance(repo_res["ok"], bool)

        # 2. prepare_docs_delivery
        prep = resolved["prepare_docs_delivery"](
            ROOT, rev, "information", "dockuri-probe", "repository", "docs/information/dockuri-probe.md"
        )
        self.assertEqual(prep["plan"]["authority"], "read-only-placement-evidence")
        self.assertEqual(len(prep["plan_sha256"]), 64)
        bad_prep = resolved["prepare_docs_delivery"](
            ROOT, rev, "information", "dockuri-probe", "repository", "README.md"
        )
        self.assertIs(bad_prep["ok"], False)
        self.assertIn("DOCS_LOCATION", {f["code"] for f in bad_prep["findings"]})

        # 3. complete_docs_delivery
        comp = resolved["complete_docs_delivery"](ROOT, rev, [], None, {})
        self.assertIs(comp["ok"], False)
        self.assertEqual(
            set(comp["completion"].keys()),
            {"artifacts", "authority", "publication_verified", "ready"},
        )
        self.assertEqual(comp["completion"]["authority"], "none")
        self.assertIs(comp["completion"]["publication_verified"], False)
        self.assertIn("DOCS_COMPLETION", {f["code"] for f in comp["findings"]})

        # 4. check_docs_fleet
        with tempfile.TemporaryDirectory() as tmpdir:
            fleet = resolved["check_docs_fleet"]([tmpdir], rev, namespaces=["wellmanifest"])
        fleet_keys = set(by_id["check_docs_fleet"]["outputSchema"]["required"])
        self.assertEqual(set(fleet.keys()), fleet_keys)
        self.assertIs(fleet["ok"], False)
        self.assertEqual(fleet["coverage"], "local-checkouts-only")
        self.assertIn("DOCS_FLEET_EMPTY", {f["code"] for f in fleet["findings"]})

        # 5 & 6. build_docs_readiness_receipt + validate_docs_readiness_receipt
        readiness_mod = loaded_modules["docs/standard/readiness.py"]
        evidence = {phase: [] for phase in readiness_mod.PHASES}
        evidence["configured"] = ["receipt://configured/1"]
        receipt = resolved["build_docs_readiness_receipt"](
            repository="wellmanifest/docs",
            standard="wellmanifest/docs",
            standard_version="0.7.0",
            standard_revision=rev,
            policy_sha256="b" * 64,
            checker_sha256="c" * 64,
            covered_roots=["docs"],
            base_sha="d" * 40,
            head_sha="e" * 40,
            phase="configured",
            observed_at="2026-12-29T15:00:00Z",
            evidence=evidence,
            generator_id="docs-readiness",
            generator_version="1.0.0",
        )
        receipt_keys = set(by_id["build_docs_readiness_receipt"]["outputSchema"]["required"])
        self.assertEqual(set(receipt.keys()), receipt_keys)
        self.assertEqual(resolved["validate_docs_readiness_receipt"](receipt), [])

        bad_receipt = json.loads(json.dumps(receipt))
        bad_receipt["evidence"]["verified"] = ["receipt://future/1"]
        findings = resolved["validate_docs_readiness_receipt"](bad_receipt)
        self.assertIn("DOCS_READINESS_EVIDENCE", {f["code"] for f in findings})

        # 7. extract_docs_dsl_blocks
        contract_mod = loaded_modules["docs/standard/change_contract.py"]
        sample_md = "```python\nprint(1)\n```\n\n```dsl\nPOLICY DEMO\n```\n"
        self.assertEqual(resolved["extract_docs_dsl_blocks"](sample_md), ["POLICY DEMO\n"])
        with self.assertRaises(contract_mod.ContractError) as ctx:
            resolved["extract_docs_dsl_blocks"]("```dsl\nUNCLOSED\n")
        self.assertEqual(ctx.exception.code, "DOCS_DSL_FENCE")


if __name__ == "__main__":
    unittest.main()
