"""Documentation gaps: what may open, close and reopen one, and what is refused."""
import copy
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_check import REV, checker

REPOSITORY = 'wellmanifest/example'
SCOPE = 'scope://github.com/wellmanifest/example'
A, B = 'b' * 40, 'c' * 40


def at(day, hour=10):
    return f'urt:v1:instant:2026-09-{day:02}T{hour:02}:00:00Z'


class GapLifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git('init', '-q')
        self.git('remote', 'add', 'origin', f'https://github.com/{REPOSITORY}.git')
        self.write('.governance/docs.json', json.dumps({
            'schema': checker.POLICY['adoption_schema'], 'repository': REPOSITORY, 'standard': 'wellmanifest/docs',
            'source_revision': REV, 'policy_sha256': checker.POLICY_SHA256}))
        self.write('docs/README.md', '[Gaps](gaps/README.md)\n')
        self.gap = self.new_gap('pilot', 'Pilot adoption')
        self.save()

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, stderr=subprocess.DEVNULL, text=True).strip()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self):
        self.git('add', '-A')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-qm', 'state')
        return self.git('rev-parse', 'HEAD')

    def new_gap(self, slug, context):
        return {'schema': 'wellmanifest.docs/gap/v1', 'id': 'urn:uritime:gap:' + slug, 'owner': REPOSITORY,
                'scope': SCOPE, 'context': context, 'title': 'No proof of ' + context, 'version': 1, 'state': 'open',
                'closes_when': 'The pinned checker passes in CI', 'source_revision': A, 'created_at': None,
                'first_observed_at': at(1), 'resolved_at': None, 'reviewed_at': at(1),
                'history': [{'event': 'opened', 'at': at(1), 'source_revision': A, 'reason': 'Audit', 'evidence': []}]}

    def save(self, *others):
        gaps = [self.gap, *others]
        for gap in gaps:
            slug = gap['id'].rsplit(':', 1)[1]
            self.write(f'docs/gaps/{slug}.md', '---\n' + json.dumps(gap) + '\n---\n# Gap\n\nNo adopter has run it yet.\n')
        self.write('docs/gaps/README.md', ''.join(f"- [{g['title']}]({g['id'].rsplit(':', 1)[1]}.md)\n" for g in gaps))
        self.git('add', '-A')

    def proof(self, name, day, result='met', revision=A, gap=None, claim=None, **changes):
        gap = gap or self.gap
        record = {'schema': 'wellmanifest.docs/evidence/v1', 'event_id': 'urn:example:event:' + name, 'owner': REPOSITORY,
                  'source': 'https://github.com/wellmanifest/example/pull/9', 'source_revision': revision,
                  'actor': 'urn:example:agent:1', 'observed_at': at(day, 9), 'status': 'verified',
                  'verified_by': 'urn:example:validator:1',
                  'claims': [{'gap': gap['id'], 'scope': gap['scope'], 'context': gap['context'],
                              'criterion': gap['closes_when'], 'result': result, **(claim or {})}], **changes}
        path = f'docs/evidence/{name}.json'
        self.write(path, json.dumps(record))
        return {'path': path, 'sha256': hashlib.sha256((self.root / path).read_bytes()).hexdigest()}

    def move(self, event, day, *proofs, revision=A, gap=None):
        gap = gap or self.gap
        gap['history'].append({'event': event, 'at': at(day), 'source_revision': revision,
                               'reason': 'Checked', 'evidence': list(proofs)})
        gap.update(version=gap['version'] + 1, state=event, source_revision=revision, reviewed_at=at(day),
                   resolved_at=at(day) if event == 'resolved' else None)

    def result(self, **kwargs):
        return checker.check(self.root, REV, today=datetime.date(2026, 9, 28), **kwargs)

    def codes(self, **kwargs):
        return {item['code'] for item in self.result(**kwargs)['findings']}

    def assertAccepted(self, **kwargs):
        self.assertEqual(self.result(**kwargs)['findings'], [])

    def refused(self, code, change, **kwargs):
        """One change to a valid gap gives exactly this finding."""
        valid = copy.deepcopy(self.gap)
        change(self.gap)
        self.save()
        self.assertEqual(self.codes(**kwargs), {code})
        self.gap = valid
        self.save()

    def test_full_cycle_keeps_every_transition(self):
        self.assertAccepted()
        steps = [('resolved', 3, 'met', A), ('reopened', 5, 'invalidated', B), ('resolved', 7, 'met', B)]
        for event, day, outcome, revision in steps:
            base = self.commit()
            self.move(event, day, self.proof(f'run-{day}', day, outcome, revision), revision=revision)
            self.save()
            self.assertAccepted(base=base)
        self.assertEqual([t['event'] for t in self.gap['history']], ['opened', 'resolved', 'reopened', 'resolved'])

    def test_two_contexts_close_independently_with_one_record(self):
        other = self.new_gap('fleet', 'Fleet adoption')
        first = self.proof('pr-9', 3)
        record = json.loads((self.root / first['path']).read_text())
        record['claims'].append({**record['claims'][0], 'gap': other['id'], 'context': other['context'], 'result': 'not_met'})
        self.write(first['path'], json.dumps(record))
        first['sha256'] = hashlib.sha256((self.root / first['path']).read_bytes()).hexdigest()
        self.move('resolved', 3, first)
        self.save(other)
        self.assertAccepted()
        self.move('resolved', 3, first, gap=other)
        self.save(other)
        self.assertEqual(self.codes(), {'DOCS_GAP_EVIDENCE'})

    def test_evidence_that_cannot_close(self):
        cases = {
            'other context': {'claim': {'context': 'Fleet adoption'}},
            'other gap': {'claim': {'gap': 'urn:uritime:gap:fleet'}},
            'other scope': {'claim': {'scope': SCOPE + '/api'}},
            'other criterion': {'claim': {'criterion': 'It looks fine'}},
            'stale revision': {'revision': B},
            'not met': {'result': 'not_met'},
            'only reported': {'status': 'reported', 'verified_by': None},
            'observed later': {'observed_at': at(4)},
            'observed before the gap': {'observed_at': at(1, 9)},
        }
        opened = copy.deepcopy(self.gap)
        for name, change in cases.items():
            with self.subTest(name):
                self.gap = copy.deepcopy(opened)
                self.move('resolved', 3, self.proof('run', 3, **change))
                self.save()
                self.assertEqual(self.codes(), {'DOCS_GAP_EVIDENCE'})

    def test_forged_missing_or_repeated_proof(self):
        good = self.proof('run', 3)
        cases = {'none': [], 'twice': [good, good], 'digest': [{**good, 'sha256': '0' * 64}],
                 'missing': [{**good, 'path': 'docs/evidence/none.json'}],
                 'outside': [{**good, 'path': 'docs/evidence/../../secret.json'}],
                 'number': [{**good, 'path': 7}], 'extra': [{**good, 'note': 'x'}]}
        opened = copy.deepcopy(self.gap)
        for name, proofs in cases.items():
            with self.subTest(name):
                self.gap = copy.deepcopy(opened)
                self.move('resolved', 3, *proofs)
                self.save()
                self.assertEqual(self.codes(), {'DOCS_GAP_EVIDENCE'})

    def test_untracked_or_linked_evidence_does_not_count(self):
        self.move('resolved', 3, self.proof('run', 3))
        self.save()
        self.git('rm', '-q', '--cached', 'docs/evidence/run.json')
        self.assertEqual(self.codes(), {'DOCS_GAP_EVIDENCE'})
        path = self.root / 'docs/evidence/run.json'
        path.rename(self.root / 'real.json')
        path.symlink_to(self.root / 'real.json')
        self.git('add', '-A')
        self.assertEqual(self.codes(), {'DOCS_GAP_EVIDENCE'})

    def test_old_evidence_cannot_close_a_reopened_gap(self):
        first = self.proof('run-3', 3)
        self.move('resolved', 3, first)
        self.move('reopened', 5, self.proof('run-5', 5, 'not_met'))
        self.move('resolved', 7, first)
        self.save()
        self.assertEqual(self.codes(), {'DOCS_GAP_EVIDENCE'})

    def test_malformed_evidence(self):
        for name, change in {'self-verified': {'verified_by': 'urn:example:agent:1'}, 'no verifier': {'verified_by': None},
                             'other owner': {'owner': 'wellmanifest/other'}, 'future': {'observed_at': at(30)},
                             'status': {'status': ['verified']}, 'claims': {'claims': []}, 'extra': {'token': 'x'},
                             'claim': {'claims': ['met']}, 'event': {'event_id': 'run 1'}, 'source': {'source': None},
                             'revision': {'source_revision': 'main'}, 'unknown status': {'status': 'trusted', 'verified_by': None},
                             'verifier of a report': {'status': 'reported'}, 'gap id': {'claim': {'gap': 'pilot'}},
                             'result': {'result': 'probably'}}.items():
            with self.subTest(name):
                self.proof('run', 3, **change)
                self.git('add', '-A')
                self.assertEqual(self.codes(), {'DOCS_EVIDENCE'})

    def test_one_claim_for_each_gap(self):
        claim = {'gap': self.gap['id'], 'scope': SCOPE, 'context': 'x', 'criterion': 'y', 'result': 'met'}
        self.proof('run', 3, claims=[claim, {**claim, 'result': 'not_met'}])
        self.git('add', '-A')
        self.assertEqual(self.codes(), {'DOCS_EVIDENCE'})

    def test_event_id_is_unique(self):
        self.proof('a', 3)
        self.proof('b', 3, event_id='urn:example:event:a')
        self.git('add', '-A')
        self.assertEqual(self.codes(), {'DOCS_EVIDENCE_DUPLICATE'})

    def test_other_json_formats_are_left_alone(self):
        for name, text in (('a', '{"schema": "other/v1"}'), ('b', '[]'), ('c', 'not json')):
            self.write(f'docs/evidence/{name}.json', text)
        self.git('add', '-A')
        self.assertAccepted()

    def test_header_rules(self):
        for field, value in {'scope': 'scope://github.com/wellmanifest/other', 'owner': 'wellmanifest/other',
                             'state': 'resolved', 'resolved_at': at(1), 'created_at': at(2), 'reviewed_at': at(30),
                             'first_observed_at': '2026-09-01', 'closes_when': ' ', 'context': [], 'version': True,
                             'source_revision': B}.items():
            with self.subTest(field):
                self.refused('DOCS_GAP', lambda gap: gap.update({field: value}))
        self.refused('DOCS_GAP', lambda gap: gap.update(note='x'))
        self.refused('DOCS_GAP', lambda gap: gap.update(source_revision='main', reviewed_at=at(2)))
        self.refused('DOCS_GAP', lambda gap: gap.pop('created_at'))

    def test_scope_prefix_is_not_enough(self):
        self.refused('DOCS_GAP', lambda gap: gap.update(scope=SCOPE + '-other'))
        self.gap['scope'] = SCOPE + '/api'
        self.save()
        self.assertAccepted()

    def test_repository_name_that_scope_cannot_express(self):
        global REPOSITORY
        original, REPOSITORY = REPOSITORY, 'wellmanifest/example_two'
        try:
            self.setUp()
            self.gap['scope'] = 'scope://github.com/wellmanifest/example-two'
            self.save()
            self.assertAccepted()
            self.refused('DOCS_GAP', lambda gap: gap.update(scope='example_two'))
        finally:
            REPOSITORY = original

    def test_transition_order(self):
        for event in ('opened', 'reopened', 'closed', ['resolved']):
            with self.subTest(event):
                self.refused('DOCS_GAP_HISTORY', lambda gap: gap['history'].append({**gap['history'][0], 'event': event, 'at': at(2)}))
        self.refused('DOCS_GAP_HISTORY', lambda gap: gap.update(history=[]))
        self.refused('DOCS_GAP_HISTORY', lambda gap: (gap['history'][0].update(source_revision='main'), gap.update(reviewed_at=at(2))))
        self.refused('DOCS_GAP_EVIDENCE', lambda gap: gap['history'][0].update(evidence=[self.proof('run', 1)]))
        self.refused('DOCS_GAP_EVIDENCE', lambda gap: gap['history'][0].update(evidence=None))
        self.refused('DOCS_GAP_HISTORY', lambda gap: gap['history'][0].update(at=at(1, 9)))

    def test_review_at_a_newer_revision(self):
        self.gap.update(source_revision=B, reviewed_at=at(2), version=2)
        self.save()
        self.assertAccepted()

    def test_location_index_and_description(self):
        text = (self.root / 'docs/gaps/pilot.md').read_text()
        self.write('docs/gaps/README.md', 'None\n')
        self.assertEqual(self.codes(), {'DOCS_INDEX'})
        self.git('rm', '-q', '-f', 'docs/gaps/README.md')
        self.assertEqual(self.codes(), {'DOCS_INDEX'})
        self.save()
        self.write('docs/gaps/pilot.md', text.replace('"urn:uritime:gap:pilot"', '"pilot"'))
        self.assertEqual(self.codes(), {'DOCS_GAP'})
        self.write('docs/gaps/pilot.md', text.replace(SCOPE, 'wellmanifest/example'))
        self.assertEqual(self.codes(), {'DOCS_GAP'})
        self.write('docs/gaps/pilot.md', text.split('# Gap')[0] + '# Gap\n')
        self.assertEqual(self.codes(), {'DOCS_GAP'})
        self.write('docs/gaps/pilot.md', text)
        self.git('mv', 'docs/gaps/pilot.md', 'docs/gaps/other.md')
        self.assertEqual(self.codes(), {'DOCS_LOCATION'})

    def test_same_gap_is_not_recorded_twice(self):
        self.save(self.new_gap('pilot-copy', 'Pilot adoption'))
        self.assertEqual(self.codes(), {'DOCS_GAP_DUPLICATE'})

    def test_history_is_append_only(self):
        self.move('resolved', 3, self.proof('run', 3))
        self.save()
        base = self.commit()

        def edit(gap):
            gap['history'][0]['reason'] = 'Something else'
            gap['version'] += 1
        self.refused('DOCS_GAP_HISTORY', edit, base=base)

        def undo(gap):
            gap['history'].pop()
            gap.update(version=gap['version'] + 1, state='open', resolved_at=None)
        self.refused('DOCS_GAP_HISTORY', undo, base=base)
        self.refused('DOCS_VERSION', lambda gap: gap.update(title='New title'), base=base)

    def test_identity_is_fixed(self):
        base = self.commit()
        self.refused('DOCS_GAP_IDENTITY', lambda gap: gap.update(context='Other', version=2), base=base)
        self.refused('DOCS_GAP_IDENTITY', lambda gap: gap.update(closes_when='Less', version=2), base=base)
        self.gap.update(created_at=at(1, 8), version=2)
        self.save()
        self.assertAccepted(base=base)
        base = self.commit()
        self.refused('DOCS_GAP_IDENTITY', lambda gap: gap.update(created_at=None, version=3), base=base)

    def test_gap_and_evidence_stay_in_the_repository(self):
        self.move('resolved', 3, self.proof('run', 3))
        self.save()
        base = self.commit()
        self.git('rm', '-q', 'docs/gaps/pilot.md')
        self.assertEqual(self.codes(base=base), {'DOCS_GAP_REMOVED'})
        self.write('docs/gaps/pilot.md', '---\n' + json.dumps(
            {'schema': checker.POLICY['redirect_schema'], 'owner': REPOSITORY}) + '\n---\n')
        self.git('add', '-A')
        self.assertIn('DOCS_GAP_REMOVED', self.codes(base=base))
        self.git('reset', '-q', '--hard', base)
        self.write('docs/evidence/run.json', (self.root / 'docs/evidence/run.json').read_text() + '\n')
        self.git('add', '-A')
        self.assertIn('DOCS_EVIDENCE_HISTORY', self.codes(base=base))

    def test_templates_match_the_policy(self):
        rules, templates = checker.POLICY['gaps'], Path(checker.PACK) / 'templates'
        meta, _ = checker.metadata((templates / 'gap.md').read_text())
        evidence = json.loads((templates / 'evidence.json').read_text())
        self.assertEqual(list(meta), rules['gap_fields'])
        self.assertEqual(list(meta['history'][0]), rules['transition_fields'])
        self.assertEqual(list(evidence), rules['evidence_fields'])
        self.assertEqual(list(evidence['claims'][0]), rules['claim_fields'])

    def test_one_version_in_all_places(self):
        version = checker.POLICY['version']
        heading = (Path(checker.PACK) / 'POLICY.md').read_text().splitlines()[0]
        self.assertEqual(re.findall(r'\d+\.\d+\.\d+', heading), [version])
        self.assertEqual((Path(checker.PACK).parents[1] / 'VERSION').read_text().strip(), version)


if __name__ == '__main__':
    unittest.main()
