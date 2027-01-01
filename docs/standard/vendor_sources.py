"""Verify immutable upstream documentation supplied by a trusted caller."""
import hashlib
import json
from pathlib import Path
import re
import subprocess


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate inventory key')
    return result


def read_inventory(path, root):
    """The CLI never discovers or loads a candidate-owned trust file."""
    path = path.resolve(strict=True)
    if (path.is_relative_to(Path(root).resolve()) or not path.is_file()
            or path.stat().st_nlink != 1):
        raise ValueError('Expected an external inventory')
    data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    if not isinstance(data, dict):
        raise ValueError('Expected an inventory object')
    return data


def pinned_bytes(root, name, revision):
    """Require one regular Git file, including for the index (revision=None)."""
    cmd = (['ls-tree', '-z', revision] if revision else ['ls-files', '-s', '-z'])

    def git(*args):
        return subprocess.check_output(['git', '--literal-pathspecs', *args], cwd=root,
                                       stderr=subprocess.DEVNULL)

    header, path = git(*cmd, '--', name).split(b'\t', 1)
    mode, second, third = header.split()
    if path != name.encode() + b'\0' or mode not in (b'100644', b'100755'):
        raise ValueError('Expected one regular file')
    if (revision and second != b'blob') or (not revision and third != b'0'):
        raise ValueError('Expected one unconflicted blob')
    return git('cat-file', 'blob', (third if revision else second).decode())


def destination(row, repository):
    if (not isinstance(row, dict) or set(row) != {'owner', 'revision', 'upstream_path', 'sha256'}
            or not all(isinstance(v, str) for v in row.values())):
        raise ValueError('Expected one complete pin')
    owner = row['owner']
    if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*', owner)
            or owner.casefold() == repository.casefold()
            or not re.fullmatch(r'[0-9a-f]{40}', row['revision']) or row['revision'] == '0' * 40
            or not re.fullmatch(r'[0-9a-f]{64}', row['sha256'])
            or not re.fullmatch(r'docs/(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)+[A-Za-z0-9_][A-Za-z0-9_.-]*\.md',
                                row['upstream_path'])):
        raise ValueError('Invalid foreign source identity')
    return 'vendor/' + owner.split('/')[1] + '/' + row['upstream_path']


def verify(root, repository, inventory, profile, declared, base, safe_path, metadata, layout):
    """Validate the entire set before exempting any path from consumer discovery."""
    if (not repository or not isinstance(inventory, dict)
            or set(inventory) != {'schema', 'repository', 'files'}
            or inventory['schema'] != profile['vendor_sources_schema']
            or inventory['repository'] != repository
            or not isinstance(inventory['files'], list) or not inventory['files']):
        raise ValueError('Invalid inventory for this repository')
    copies = {}
    schemas = (profile['document_schema'], profile['compact']['document_schema'])
    refs = (None, 'HEAD', base) if base else (None, 'HEAD')
    for row in inventory['files']:
        name = destination(row, repository)
        if name in copies or name in declared or safe_path(root, name) != Path(name):
            raise ValueError('Duplicate, explicit or unsafe destination')
        if not (root / name).is_file():
            raise ValueError('Missing vendored file')
        data = (root / name).read_bytes()
        if (hashlib.sha256(data).hexdigest() != row['sha256']
                or any(pinned_bytes(root, name, ref) != data for ref in refs)):
            raise ValueError('Source, index, checkout and committed bytes must agree')
        meta, _ = metadata(data.decode('utf-8'), pairs=unique_object)
        if (meta.get('schema') not in schemas or meta.get('scope') != 'repository'
                or meta.get('owner') != row['owner']
                or not isinstance(meta.get('id'), str) or not isinstance(meta.get('kind'), str)
                or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', meta['id'])):
            raise ValueError('Missing or divergent upstream document identity')
        upstream, _ = layout(row['owner'], meta['kind'], meta['id'], meta['schema'] == schemas[1])
        if upstream.as_posix() != row['upstream_path']:
            raise ValueError('Pin must refer to the upstream canonical document')
        copies[name] = dict(row, path=name)
    return [copies[name] for name in sorted(copies)]
