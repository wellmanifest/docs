"""DOCS-014: documentation gaps, their evidence and their append-only history.

Read-only and offline. It checks that records agree with each other and with the
trusted base. It cannot check that an actor, a URL or a stated result is genuine.
"""
import datetime as dt
import hashlib
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

# Forms of wellmanifest/urg; this profile defines no identifier or time grammar.
GAP_ID = re.compile(r'urn:uritime:gap:([a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)')
SCOPE = re.compile(r'scope://(?![a-z0-9.-]*\.\.)[a-z0-9](?:[a-z0-9.-]{0,61}[a-z0-9])?(?:/[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?){2,4}')
INSTANT = re.compile(r'urt:v1:instant:([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{0,5}[1-9])?)Z')
URI = re.compile(r'[A-Za-z][A-Za-z0-9+.-]*:[!#-;=?-\[\]_a-z~]+')
SHA40 = re.compile(r'[0-9a-f]{40}')
SHA256 = re.compile(r'[0-9a-f]{64}')
# Fields that identify a gap. Another value describes another gap.
IDENTITY = ('id', 'owner', 'scope', 'context', 'closes_when', 'first_observed_at')
STATE_AFTER = {'opened': 'open', 'resolved': 'resolved', 'reopened': 'reopened'}
MAY_FOLLOW = {None: {'opened'}, 'opened': {'resolved'}, 'resolved': {'reopened'}, 'reopened': {'resolved'}}


class GapError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _require(condition, code, message):
    if not condition:
        raise GapError(code, message)


def _closed(value, fields, code, where):
    _require(isinstance(value, dict) and set(value) == set(fields), code,
             where + ' requires exactly these fields: ' + ', '.join(fields))


def _match(pattern, value):
    return pattern.fullmatch(value) if isinstance(value, str) else None


def _text(value, code, where):
    _require(isinstance(value, str) and value.strip() and len(value) <= 2000, code,
             where + ' must be a non-empty text of at most 2000 characters')


def _instant(value, code, where):
    match = _match(INSTANT, value)
    try:
        return dt.datetime.fromisoformat(match.group(1)).replace(tzinfo=dt.timezone.utc)
    except (AttributeError, ValueError):
        raise GapError(code, where + ' must be a urt:v1:instant in UTC') from None


def _address(record, repository, code):
    _require(record['owner'] == repository, code, 'owner must be this repository')
    _require(_match(SCOPE, record['scope']), code, 'scope must be a scope:// address')
    own = 'scope://github.com/' + str(repository).lower()
    # Names with characters that Scope cannot express are bound by owner only.
    if SCOPE.fullmatch(own):
        _require(record['scope'] == own or record['scope'].startswith(own + '/'), code,
                 'scope must belong to this repository: ' + own)


def _git(root, *args):
    return subprocess.run(['git', *args], cwd=root, capture_output=True, check=False)


def _base_records(root, base, directory, suffix):
    listed = _git(root, 'ls-tree', '-r', '-z', '--name-only', base, '--', directory.as_posix() + '/')
    if listed.returncode:
        raise GapError('DOCS_BASE', 'Cannot list records of the trusted base')
    for name in sorted(filter(None, listed.stdout.decode().split('\0'))):
        if name.endswith(suffix):
            yield name, _git(root, 'show', base + ':' + name).stdout


def _json(content):
    try:
        value = json.loads(content)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _header(content):
    match = re.match(rb'\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)', content, re.S)
    return _json(match.group(1)) if match else None


class Records:
    """One audit of one checkout; `fail(code, path, message)` receives findings."""

    def __init__(self, root, repository, files, policy, safe_path, base, today, fail):
        self.root, self.repository, self.files = root, repository, files
        self.policy, self.safe_path, self.base, self.fail = policy['gaps'], safe_path, base, fail
        self.today = today or dt.datetime.now(dt.timezone.utc).date()
        override = policy['profile']['repository_overrides'].get(repository, {})
        docs = PurePosixPath(override.get('docs_root', policy['profile']['docs_root'])) / override.get('prefix', '')
        self.gaps = docs / self.policy['gap_directory']
        self.evidence_directory = docs / self.policy['evidence_directory']
        self.evidence, self.subjects = {}, {}
        self._load_evidence()
        if base:
            self._protect_history()

    def _read(self, name):
        if name not in self.files or self.safe_path(self.root, name) is None:
            return None
        try:
            return (self.root / name).read_bytes()
        except OSError:
            return None

    def _load_evidence(self):
        events = {}
        for name in sorted(self.files):
            if PurePosixPath(name).parent != self.evidence_directory or not name.endswith('.json'):
                continue
            content = self._read(name)
            record = _json(content) if content is not None else None
            if record is None or record.get('schema') != self.policy['evidence_schema']:
                continue  # Another format; it cannot support a gap.
            try:
                self._check_evidence(record)
                _require(record['event_id'] not in events, 'DOCS_EVIDENCE_DUPLICATE',
                         'event_id is already used by ' + str(events.get(record['event_id'])))
            except GapError as error:
                self.fail(error.code, name, str(error))
                continue
            events[record['event_id']] = name
            self.evidence[name] = (record, hashlib.sha256(content).hexdigest())

    def _check_evidence(self, record):
        code = 'DOCS_EVIDENCE'
        _closed(record, self.policy['evidence_fields'], code, 'Evidence')
        _require(record['owner'] == self.repository, code, 'owner must be this repository')
        for field in ('event_id', 'source', 'actor'):
            _require(_match(URI, record[field]), code, field + ' must be a URI')
        _require(_match(SHA40, record['source_revision']), code, 'source_revision must be a full commit SHA')
        observed = _instant(record['observed_at'], code, 'observed_at')
        _require(observed.date() <= self.today, code, 'observed_at is in the future')
        _require(record['status'] in self.policy['evidence_statuses'], code, 'Unknown status')
        if record['status'] == 'verified':
            _require(_match(URI, record['verified_by']) and record['verified_by'] != record['actor'], code,
                     'Verified evidence names a verifier other than its actor')
        else:
            _require(record['verified_by'] is None, code, 'Reported evidence has no verifier')
        claims = record['claims']
        _require(isinstance(claims, list) and 1 <= len(claims) <= 64, code, 'Expected 1 to 64 claims')
        for claim in claims:
            _closed(claim, self.policy['claim_fields'], code, 'Claim')
            _require(_match(GAP_ID, claim['gap']), code, 'Claim must name a gap')
            _require(claim['result'] in self.policy['claim_results'], code, 'Unknown claim result')
        _require(len({claim['gap'] for claim in claims}) == len(claims), code, 'One claim for each gap')

    def _protect_history(self):
        try:
            for name, content in _base_records(self.root, self.base, self.evidence_directory, '.json'):
                previous = _json(content)
                if previous and previous.get('schema') == self.policy['evidence_schema'] and self._read(name) != content:
                    self.fail('DOCS_EVIDENCE_HISTORY', name, 'Evidence is never changed or removed; add a new record')
            for name, content in _base_records(self.root, self.base, self.gaps, '.md'):
                previous = _header(content)
                if not previous or previous.get('schema') != self.policy['gap_schema']:
                    continue
                current = self._read(name)
                current = _header(current) if current is not None else None
                if not current or current.get('schema') != self.policy['gap_schema']:
                    self.fail('DOCS_GAP_REMOVED', name, 'A gap stays in its file, also after it is resolved')
                else:
                    self._compare(name, previous, current)
        except GapError as error:
            self.fail(error.code, str(self.base), str(error))

    def _compare(self, name, previous, current):
        changed = [field for field in IDENTITY if previous.get(field) != current.get(field)]
        if previous.get('created_at') is not None and previous['created_at'] != current.get('created_at'):
            changed.append('created_at')
        if changed:
            self.fail('DOCS_GAP_IDENTITY', name, 'Open a new gap instead of changing: ' + ', '.join(changed))
        old, new = previous.get('history'), current.get('history')
        if isinstance(old, list) and (not isinstance(new, list) or new[:len(old)] != old):
            self.fail('DOCS_GAP_HISTORY', name, 'Earlier transitions must stay unchanged; append a new one')

    def check_gap(self, name, meta, body):
        try:
            self._check_gap(name, meta, body)
        except GapError as error:
            self.fail(error.code, name, str(error))

    def _check_gap(self, name, meta, body):
        code = 'DOCS_GAP'
        _closed(meta, self.policy['gap_fields'], code, 'Gap')
        match = _match(GAP_ID, meta['id'])
        _require(match, code, 'id must be urn:uritime:gap:<id>')
        expected = self.gaps / (match.group(1) + '.md')
        _require(name == expected.as_posix(), 'DOCS_LOCATION', 'Expected ' + expected.as_posix())
        _address(meta, self.repository, code)
        for field in ('title', 'context', 'closes_when'):
            _text(meta[field], code, field)
        _require(type(meta['version']) is int and meta['version'] >= 1, code, 'version must be a positive integer')
        _require(_match(SHA40, meta['source_revision']), code, 'source_revision must be a full commit SHA')
        _require(re.sub(r'^\s*#+[^\n]*$', '', body, flags=re.M).strip(), code, 'Describe what is missing below the header')
        subject = (meta['scope'], meta['context'], meta['closes_when'])
        _require(subject not in self.subjects, 'DOCS_GAP_DUPLICATE',
                 'Same scope, context and criterion as ' + str(self.subjects.get(subject)))
        self.subjects[subject] = name

        observed = _instant(meta['first_observed_at'], code, 'first_observed_at')
        if meta['created_at'] is not None:
            _require(_instant(meta['created_at'], code, 'created_at') <= observed, code,
                     'created_at cannot be later than first_observed_at; use null when it is unknown')
        last, last_at = self._check_history(meta, observed)
        reviewed = _instant(meta['reviewed_at'], code, 'reviewed_at')
        _require(last_at <= reviewed and reviewed.date() <= self.today, code,
                 'reviewed_at must not precede the last transition or lie in the future')
        _require(reviewed > last_at or meta['source_revision'] == last['source_revision'], code,
                 'source_revision differs from the last transition without a later review')
        _require(meta['state'] == STATE_AFTER[last['event']], code, 'state must follow from the last transition')
        _require(meta['resolved_at'] == (last['at'] if last['event'] == 'resolved' else None), code,
                 'resolved_at must be the time of the current closure, or null')
        self._check_index(name, match.group(1))

    def _check_history(self, meta, observed):
        code = 'DOCS_GAP_HISTORY'
        history = meta['history']
        _require(isinstance(history, list) and history, code, 'History starts with the opened transition')
        event = previous_at = None
        for entry in history:
            _closed(entry, self.policy['transition_fields'], code, 'Transition')
            following = MAY_FOLLOW[event]
            _require(isinstance(entry['event'], str) and entry['event'] in following, code,
                     'Expected transition: ' + ', '.join(sorted(following)))
            _text(entry['reason'], code, 'reason')
            _require(_match(SHA40, entry['source_revision']), code, 'Transition needs a full commit SHA')
            at = _instant(entry['at'], code, 'at')
            _require(at >= observed if previous_at is None else at > previous_at, code,
                     'Transitions must be in time order')
            self._check_proof(meta, entry, at, previous_at)
            event, previous_at = entry['event'], at
        return history[-1], previous_at

    def _check_proof(self, meta, entry, at, previous_at):
        code = 'DOCS_GAP_EVIDENCE'
        proofs = entry['evidence']
        _require(isinstance(proofs, list), code, 'evidence must be a list')
        if entry['event'] == 'opened':
            _require(not proofs, code, 'Opening a gap needs a reason, not evidence')
            return
        _require(proofs, code, entry['event'] + ' requires evidence')
        accepted = {'met'} if entry['event'] == 'resolved' else {'not_met', 'invalidated'}
        seen = set()
        for proof in proofs:
            _closed(proof, ('path', 'sha256'), code, 'Evidence reference')
            path = proof['path']
            _require(isinstance(path, str) and path not in seen, code, 'Each evidence path is cited once')
            seen.add(path)
            _require(path in self.evidence, code, 'Not a valid tracked evidence record: ' + path)
            record, digest = self.evidence[path]
            _require(_match(SHA256, proof['sha256']) and proof['sha256'] == digest, code,
                     'Bytes differ from the cited digest: ' + path)
            _require(record['status'] == 'verified', code, 'Reported evidence cannot change a state: ' + path)
            _require(record['source_revision'] == entry['source_revision'], code,
                     'Evidence concerns another revision: ' + path)
            when = _instant(record['observed_at'], code, 'observed_at')
            _require(previous_at < when <= at, code,
                     'Evidence must be observed after the previous transition and before this one: ' + path)
            claim = next((c for c in record['claims'] if c['gap'] == meta['id']), None)
            _require(claim and (claim['scope'], claim['context'], claim['criterion'])
                     == (meta['scope'], meta['context'], meta['closes_when']), code,
                     'Evidence concerns another gap, scope, context or criterion: ' + path)
            _require(claim['result'] in accepted, code,
                     'Evidence result does not support ' + entry['event'] + ': ' + path)

    def _check_index(self, name, slug):
        index = (self.gaps / 'README.md').as_posix()
        content = self._read(index)
        _require(content is not None, 'DOCS_INDEX', 'Tracked index required: ' + index)
        _require(re.search(r'\]\((?:\./)?' + re.escape(slug) + r'\.md(?:#[^)]*)?\)', content.decode(errors='replace')),
                 'DOCS_INDEX', 'Link the gap from ' + index)
