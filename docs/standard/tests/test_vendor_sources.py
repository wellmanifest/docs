"""Verified copies never confer acceptance, even when the caller provides pins."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import test_check as fixture

checker, REV = fixture.checker, fixture.REV


class VendorSources(unittest.TestCase):
    def setUp(self):
        self.repo = fixture.Conformance()
        self.repo.setUp()
        self.addCleanup(self.repo.doCleanups)
        self.root = self.repo.root
        self.git = self.repo.git
        self.repo.meta.update(scope='repository', owner='subactor/example')
        self.repo.write_doc()
        self.name = 'vendor/sender/docs/refactoring/publication.md'
        self.path = self.root / self.name
        self.path.parent.mkdir(parents=True)
        text = (self.root / self.repo.name).read_text().replace('subactor/example', 'other/sender')
        self.path.write_text(text)
        self.pin = dict(owner='other/sender', revision='d' * 40, upstream_path=self.repo.name,
                        sha256=hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.inventory = dict(schema='wellmanifest.docs/vendor-sources/v1',
                              repository='subactor/example', files=[self.pin])
        self.base = self.commit()

    def commit(self):
        self.git('add', '.')
        return self.repo.commit_base()

    def check(self, **kw):
        return self.repo.check(vendor_sources=self.inventory, **kw)

    def rejected(self, **kw):
        result = self.check(**kw)
        self.assertFalse(result['ok'])
        self.assertIn('DOCS_VENDOR_SOURCE', {f['code'] for f in result['findings']})
        self.assertEqual(result['vendor_sources_verified'], [])

    def test_requires_an_independent_caller(self):
        (self.root / '.governance/vendor-sources.json').write_text(json.dumps(self.inventory))
        self.git('add', '.')
        self.assertIn('DOCS_OWNER', self.repo.codes())
        result = self.check(base=self.base)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['documents_checked'], 1)
        self.assertEqual(result['managed_copies_verified'], [])
        self.assertEqual(result['vendor_sources_verified'], [dict(self.pin, path=self.name)])

    def test_no_deliverable_can_be_filtered(self):
        for name in (self.name, str(self.path), self.name.replace('docs/', './docs/')):
            with self.subTest(name=name):
                self.rejected(deliverables=iter([name]))

    def test_rejects_bad_schema_scope_or_duplicate_paths_atomically(self):
        good = self.inventory
        for bad in ([], {}, dict(good, schema='unknown'), dict(good, repository='other/repo'),
                    dict(good, files=[]), dict(good, extra=True), dict(good, files=[None]),
                    dict(good, files=[self.pin, self.pin])):
            with self.subTest(bad=bad):
                self.inventory = bad
                self.rejected()

    def test_rejects_malformed_pin_missing_file_or_wrong_repository(self):
        changes = [{'revision': value} for value in ('0' * 40, 'HEAD', None, 'a' * 39)]
        changes += [{'owner': o} for o in ('OTHER/sender', 'other', 'subactor/example', 'x/..')]
        changes += [{'upstream_path': s} for s in ('docs/../secret.md', 'docs//refactoring/publication.md',
                                                   self.name, '../README.md', 'docs/refactoring/missing.md')]
        changes += [{'foo': False}, {'sha256': 'x' * 64}, {'sha256': 'e' * 64}]
        for change in changes:
            with self.subTest(change=change):
                self.inventory['files'] = [dict(self.pin, **change)]
                self.rejected()

    def test_staged_bytes_must_match_even_after_the_checkout_is_restored(self):
        original = self.path.read_bytes()
        self.path.write_bytes(original + b' ')
        self.rejected()
        self.git('add', '.')
        self.path.write_bytes(original)
        self.rejected()

    def test_cannot_repin_new_bytes_in_the_review_diff(self):
        self.path.write_bytes(self.path.read_bytes() + b' ')
        self.pin['sha256'] = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.git('add', '.')
        self.rejected()
        self.commit()
        self.rejected(base=self.base)

    def test_ownership_and_canonical_upstream_path_are_required_even_with_a_matching_pin(self):
        text = self.path.read_text()
        for old, new in [('other/sender', 'another/sender'), ('publication', 'another'),
                         ('"repository"', '"organization"')]:
            with self.subTest(old=old):
                self.path.write_text(text.replace(old, new))
                self.pin['sha256'] = hashlib.sha256(self.path.read_bytes()).hexdigest()
                self.commit()
                self.rejected()

    def test_ambiguous_upstream_ownership_fails_even_for_byte_identical_copies(self):
        data = self.path.read_text().replace('"owner":', '"owner": "subactor/example", "owner":')
        self.path.write_text(data)
        self.pin['sha256'] = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.commit()
        self.rejected()

    def test_one_missing_copy_invalidates_the_entire_set(self):
        self.inventory['files'].append(dict(self.pin, upstream_path='docs/refactoring/missing.md'))
        self.rejected()
        self.assertIn('DOCS_OWNER', {f['code'] for f in self.check()['findings']})

    def test_missing_or_untracked_file(self):
        self.git('rm', '--cached', self.name)
        self.rejected()
        self.path.unlink()
        self.rejected()

    def test_link_to_identical_bytes_and_linked_parent(self):
        other = self.root / 'copy'
        self.path.rename(other)
        self.path.symlink_to(other)
        self.rejected()
        self.path.unlink()
        other.rename(self.path)
        self.path.parent.rename(self.root / 'alternate')
        self.path.parent.symlink_to(self.root / 'alternate', target_is_directory=True)
        self.rejected()

    def test_completion_revalidates_inputs_and_binds_the_original_inventory(self):
        plan = checker.prepare_delivery(self.root, REV, self.repo.meta['kind'], self.repo.meta['id'],
                                        'repository', self.repo.name, vendor_sources=self.inventory)
        self.assertTrue(plan['ok'], plan)
        def complete(pins):
            return checker.complete_delivery(self.root, REV, [self.repo.name], self.base, plan,
                                             vendor_sources=pins)
        verified = complete(self.inventory)
        self.assertTrue(verified['completion']['ready'], verified)
        self.assertFalse(verified['completion']['publication_verified'])
        self.assertEqual(verified['completion']['authority'], 'none')
        self.assertFalse(complete(None)['ok'])
        changed = copy.deepcopy(self.inventory)
        changed['files'][0]['revision'] = 'e' * 40
        self.assertFalse(complete(changed)['ok'])
        self.path.write_bytes(self.path.read_bytes() + b' ')
        self.assertFalse(complete(self.inventory)['ok'])

    def test_cli_requires_explicit_external_inventory_and_single_root(self):
        with tempfile.TemporaryDirectory() as external:
            path = Path(external) / 'trusted.json'
            path.write_text(json.dumps(self.inventory))
            def run(location, mode='--root'):
                return subprocess.run([sys.executable, '-B', str(checker.PACK / 'check.py'), mode,
                                       str(self.root), '--standard-revision', REV, '--vendor-sources',
                                       str(location)], text=True, capture_output=True)
            result = run(path)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)['vendor_sources_verified'][0]['path'], self.name)
            self.assertEqual(run(path, '--fleet').returncode, 2)
            inside = self.root / 'candidate.json'
            inside.write_bytes(path.read_bytes())
            self.assertEqual(run(inside).returncode, 2)
            path.unlink()
            path.hardlink_to(inside)
            self.assertEqual(run(path).returncode, 2)
            path.unlink()
            path.symlink_to(inside)
            self.assertEqual(run(path).returncode, 2)
            path.unlink()
            for data in ('null', '{"files": [], "files": []}', '{'):
                path.write_text(data)
                self.assertEqual(run(path).returncode, 2)

    def test_cli_completion_requires_resubmitted_trusted_evidence(self):
        with tempfile.TemporaryDirectory() as external:
            path = Path(external) / 'trusted.json'
            path.write_text(json.dumps(self.inventory))
            plan = Path(external) / 'plan.json'
            flags = [sys.executable, '-B', str(checker.PACK / 'check.py'), '--root', str(self.root),
                     '--standard-revision', REV, '--deliverable', self.repo.name]
            inventory = ['--vendor-sources', str(path)]
            out = subprocess.check_output(flags + inventory + [
                '--prepare', '--kind', self.repo.meta['kind'], '--id', 'publication', '--scope', 'repository'])
            plan.write_bytes(out)
            done = flags + ['--complete', '--base', self.base, '--prepared-plan', str(plan)]
            result = json.loads(subprocess.check_output(done + inventory))
            self.assertTrue(result['completion']['ready'])
            self.assertFalse(result['completion']['publication_verified'])
            self.assertEqual(len(result['completion']['artifacts']), 2)
            result = subprocess.run(done, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(json.loads(result.stdout)['completion']['ready'])
