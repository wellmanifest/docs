"""Exercise the three placement receipts with the actual standard and Git fixtures."""
import copy
import json
from pathlib import Path
import unittest

import test_vendor_sources as source


CATALOG = Path(__file__).resolve().parents[3] / 'operations/dockuri.json'
CHECK = 'check_docs_repository'
PREPARE = 'prepare_docs_delivery'
COMPLETE = 'complete_docs_delivery'


class OperationResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ops = json.loads(CATALOG.read_bytes())['operations']
        cls.operations = {op['id']: op for op in ops}

    def setUp(self):
        self.fixture = f = source.VendorSources()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.options = dict(managed_copies=f.repo.managed_copy(), vendor_sources=f.inventory)
        self.base = f.commit()
        self.args = (f.root, source.REV, f.repo.meta['kind'], f.repo.meta['id'],
                     'repository', f.repo.name)

    def verify(self, name, actual):
        # Keep the repository's standard-library test command dependency-free.
        schema = self.operations[name]['outputSchema']
        self.assert_fields(schema, actual)
        branch = schema['then'] if actual['ok'] else schema['else']
        self.assert_fields(branch, actual)

    def assert_fields(self, schema, value):
        """Check concrete receipt fields, including the selected success/failure branch."""
        if 'const' in schema:
            self.assertIs(type(value), type(schema['const']))
            self.assertEqual(value, schema['const'])
        if 'type' in schema:
            types = {str: 'string', int: 'integer', bool: 'boolean', type(None): 'null',
                     dict: 'object', list: 'array'}
            allowed = schema['type']
            self.assertIn(types[type(value)], allowed if isinstance(allowed, list) else [allowed])
        if isinstance(value, dict):
            self.assertLessEqual(set(schema.get('required', [])), set(value))
            for key, child in value.items():
                rule = schema.get('properties', {}).get(key, schema.get('additionalProperties'))
                self.assertIsNot(rule, False, key)
                if rule:
                    self.assert_fields(rule, child)
        if isinstance(value, list):
            self.assertLessEqual(schema.get('minItems', 0), len(value))
            self.assertGreaterEqual(schema.get('maxItems', len(value)), len(value))
            if 'items' in schema:
                for item in value:
                    self.assert_fields(schema['items'], item)
        if isinstance(value, str) and 'pattern' in schema:
            self.assertRegex(value, schema['pattern'])

    def receipts(self):
        f = self.fixture
        checker = source.checker
        plan = checker.prepare_delivery(*self.args, **self.options)
        options = dict(self.options, redirect_provenance_revision=self.base)
        audit = checker.check(f.root, source.REV, base=self.base, **options)
        done = checker.complete_delivery(f.root, source.REV, [f.repo.name], self.base,
                                         plan, **options)
        return {CHECK: audit, PREPARE: plan, COMPLETE: done}

    def test_verified_copies_and_completion(self):
        receipts = self.receipts()
        for name, result in receipts.items():
            with self.subTest(operation=name):
                self.assertTrue(result['ok'], result)
                self.verify(name, result)
        for name in (CHECK, COMPLETE):
            result = receipts[name]
            self.assertEqual(len(result['managed_copies_verified']), 1)
            self.assertEqual(len(result['vendor_sources_verified']), 1)
            self.assertEqual(result['redirect_provenance_revision'], self.base)
        self.assertEqual(len(receipts[COMPLETE]['completion']['artifacts']), 2)

    def test_ordinary_invocations_and_failed_provenance(self):
        f = self.fixture
        f.path.unlink()
        f.git('add', '-u')
        base = f.commit()
        kw = dict(managed_copies=self.options['managed_copies'])
        plan = source.checker.prepare_delivery(*self.args, **kw)
        done = source.checker.complete_delivery(f.root, source.REV, [f.repo.name], base,
                                                plan, **kw)
        self.assertTrue(done['ok'], done)
        self.verify(PREPARE, plan)
        self.verify(COMPLETE, done)
        self.assertNotIn('vendor_sources_verified', done)
        self.assertNotIn('redirect_provenance_revision', done)
        bad = source.checker.check(f.root, source.REV, base=base,
                                   redirect_provenance_revision='HEAD', **kw)
        self.assertFalse(bad['ok'])
        self.assertIsNone(bad['redirect_provenance_revision'])
        self.verify(CHECK, bad)

    def test_compact_delivery_plan_and_review_warning(self):
        from datetime import date
        plan = source.checker.prepare_delivery(
            self.fixture.root, source.REV, 'bugfix', 'dns-timeout', 'repository',
            'docs/BUGFIX/DNS_TIMEOUT.md', compact=True, **self.options)
        self.assertTrue(plan['ok'], plan)
        self.assertEqual(plan['plan']['document_schema'],
                         source.checker.POLICY['compact']['document_schema'])
        self.verify(PREPARE, plan)
        audit = source.checker.check(self.fixture.root, source.REV, today=date.max,
                                     **self.options)
        self.assertTrue(audit['warnings'], audit)
        self.verify(CHECK, audit)

    def test_short_and_full_failure_receipts(self):
        checker = source.checker
        absent = self.fixture.root / 'absent'
        failed = [
            (CHECK, checker.check(absent, source.REV)),
            (COMPLETE, checker.complete_delivery(absent, source.REV, [], None, {})),
            (PREPARE, checker.prepare_delivery(absent, *self.args[1:])),
            (PREPARE, checker.prepare_delivery(*self.args[:2], 'unknown', *self.args[3:])),
            (PREPARE, checker.prepare_delivery(*self.args[:-1], 'README.md', **self.options)),
        ]
        for name, actual in failed:
            with self.subTest(operation=name, keys=sorted(actual)):
                self.assertFalse(actual['ok'])
                self.verify(name, actual)
                with self.assertRaises(AssertionError):
                    self.verify(name, dict(actual, findings=[]))

    def test_malformed_evidence_and_grants_are_rejected(self):
        receipts = self.receipts()
        changes = [
            (CHECK, ('managed_copies_verified',), True),
            (CHECK, ('managed_copies_verified', 0, 'extra'), 'forged'),
            (CHECK, ('vendor_sources_verified', 0, 'revision'), 'HEAD'),
            (CHECK, ('redirect_provenance_revision',), 'HEAD'),
            (CHECK, ('warnings',), [{'code': 'x', 'execute': True}]),
            (PREPARE, ('plan', 'authority'), 'execute'),
            (PREPARE, ('plan', 'managed_copies', 'extra.md'), 'bad'),
            (PREPARE, ('plan', 'vendor_sources', 0, 'approved'), True),
            (PREPARE, ('plan_sha256',), 'z' * 64),
            (COMPLETE, ('completion', 'publication_verified'), True),
            (COMPLETE, ('completion', 'ready'), False),
            (COMPLETE, ('completion', 'artifacts', 0, 'sha256'), 'bad'),
            (COMPLETE, ('completion', 'artifacts'), []),
            (COMPLETE, ('grants_execution_authority',), True),
        ]
        for name, path, value in changes:
            with self.subTest(operation=name, path=path):
                changed = parent = copy.deepcopy(receipts[name])
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = value
                with self.assertRaises(AssertionError):
                    self.verify(name, changed)

    def test_trusted_source_inventory_is_not_an_operation_input(self):
        for name in (CHECK, PREPARE, COMPLETE):
            op = self.operations[name]
            self.assertEqual(op['effects'], ['read'])
            self.assertIs(op['inputSchema']['additionalProperties'], False)
            self.assertNotIn('vendor_sources', op['inputSchema']['properties'])
            self.assertEqual(op['outputSchema']['if'], {'properties': {'ok': {'const': True}}})
