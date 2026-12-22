"""Layer 1 read-only offline npm .tgz / Python .whl archive auditor."""
import argparse
import base64
import csv
import hashlib
import io
import json
import os
import posixpath
import re
import stat
import sys
import tarfile
import zipfile
from email import policy
from email.parser import BytesParser
MAX_MEMBERS, MAX_READ, MAX_TOTAL = (4096, 2 * 1024 * 1024, 16 * 1024 * 1024)
LEVEL = {'warn': 0, 'fail': 1, 'error': 2}
DRIVE = re.compile('^[A-Za-z]:')

class Audit:

    def __init__(self):
        self.findings = []
        self.worst = -1

    def add(self, kind, level, **record):
        self.worst = max(self.worst, LEVEL[level])
        self.findings.append({'kind': kind, 'record': record})

    def status(self):
        return 'PASS' if self.worst < 0 else ('WARN', 'FAIL', 'ERROR')[self.worst]

    def code(self):
        return {'PASS': 0, 'WARN': 0, 'FAIL': 1, 'ERROR': 2}[self.status()]

def safe_name(name, is_dir=False):
    if not isinstance(name, str) or not name or chr(0) in name or (chr(92) in name):
        return None
    if name.startswith('/') or DRIVE.match(name) or ':' in name:
        return None
    raw = name[:-1] if is_dir and name.endswith('/') else name
    return raw if all((p and p not in ('.', '..') for p in raw.split('/'))) else None

def resolve_rel(base, rel):
    if not isinstance(rel, str) or not rel:
        return None
    raw = safe_name(rel[2:] if rel.startswith('./') else rel)
    return posixpath.join(base, raw) if raw else None

def check_ref(files, base, ref, field, audit):
    target = resolve_rel(base, ref)
    if target is None:
        audit.add('unsafe-path', 'fail', field=field, ref=ref)
    elif target not in files:
        if field == 'main':
            candidates = [target + ext for ext in ('.js', '.json', '.node')]
            candidates += [target + '/index' + ext for ext in ('.js', '.json', '.node')]
            if not any(candidate in files for candidate in candidates):
                audit.add('main-target-unverified', 'warn', field=field, target=target)
        else:
            audit.add('entrypoint-target-missing', 'fail', field=field, target=target)

def load_tar(path, audit):
    files, seen, total = ({}, set(), 0)
    try:
        with tarfile.open(path, 'r:gz') as tf:
            for index, m in enumerate(tf):
                if index >= MAX_MEMBERS:
                    audit.add('member-cap', 'error', limit=MAX_MEMBERS)
                    return None
                if m.size < 0 or m.size > MAX_READ:
                    audit.add('inaccessible-data', 'error', path=m.name, reason='per-read cap')
                    return None
                total += m.size
                if total > MAX_TOTAL:
                    audit.add('inaccessible-data', 'error', reason='total cap')
                    return None
                isdir = m.isdir()
                raw = safe_name(m.name, isdir)
                if raw is None:
                    audit.add('unsafe-path', 'fail', name=m.name)
                    continue
                if raw.casefold() in seen:
                    audit.add('duplicate-name', 'fail', name=raw)
                    continue
                seen.add(raw.casefold())
                if isdir:
                    continue
                if not m.isfile():
                    audit.add('nonregular-entry', 'fail', name=raw)
                    continue
                fh = tf.extractfile(m)
                if fh is None:
                    audit.add('inaccessible-data', 'error', path=raw)
                    continue
                with fh:
                    data = fh.read(MAX_READ + 1)
                if len(data) != m.size:
                    audit.add('malformed-archive', 'error', path=raw, reason='size')
                    continue
                files[raw] = data
    except (tarfile.TarError, OSError, EOFError) as e:
        audit.add('inaccessible-data' if isinstance(e, PermissionError) else 'malformed-archive', 'error', error=type(e).__name__)
        return None
    return files

def load_zip(path, audit):
    files, seen, total = ({}, set(), 0)
    try:
        with zipfile.ZipFile(path) as zf:
            for index, zi in enumerate(zf.infolist()):
                if index >= MAX_MEMBERS:
                    audit.add('member-cap', 'error', limit=MAX_MEMBERS)
                    return None
                isdir = zi.is_dir() or zi.filename.endswith('/')
                raw = safe_name(zi.filename, isdir)
                if raw is None:
                    audit.add('unsafe-path', 'fail', name=zi.filename)
                    continue
                if raw.casefold() in seen:
                    audit.add('duplicate-name', 'fail', name=raw)
                    continue
                seen.add(raw.casefold())
                mode = zi.external_attr >> 16 & 61440
                if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                    audit.add('nonregular-entry', 'fail', name=raw)
                    continue
                if isdir:
                    continue
                if zi.file_size > MAX_READ:
                    audit.add('inaccessible-data', 'error', path=raw, reason='per-read cap')
                    continue
                total += zi.file_size
                if total > MAX_TOTAL:
                    audit.add('inaccessible-data', 'error', reason='total cap')
                    return None
                with zf.open(zi) as fh:
                    data = fh.read(MAX_READ + 1)
                if len(data) != zi.file_size:
                    audit.add('malformed-archive', 'error', path=raw, reason='size')
                    continue
                files[raw] = data
    except (zipfile.BadZipFile, OSError, RuntimeError, EOFError) as e:
        audit.add('inaccessible-data' if isinstance(e, PermissionError) else 'malformed-archive', 'error', error=type(e).__name__)
        return None
    return files

def audit_npm(files, inp, a):
    pp = 'package/package.json'
    if pp not in files:
        a.add('missing-required', 'fail', path=pp)
        return
    try:
        pkg = json.loads(files[pp].decode('utf-8'))
        if not isinstance(pkg, dict) or not isinstance(pkg.get('name'), str) or (not pkg['name'].strip()) or (not isinstance(pkg.get('version'), str)) or (not pkg['version'].strip()):
            raise ValueError
    except Exception:
        a.add('invalid-manifest', 'fail', path=pp)
        return
    if inp.get('expected_name') is not None and pkg.get('name') != inp['expected_name']:
        a.add('name-mismatch', 'fail', expected=inp['expected_name'], actual=pkg.get('name'))
    if pkg.get('version') != inp.get('expected_version'):
        a.add('version-mismatch', 'fail', expected=inp.get('expected_version'), actual=pkg.get('version'))
    if 'main' in pkg:
        check_ref(files, 'package', pkg.get('main'), 'main', a)
    binv = pkg.get('bin')
    if isinstance(binv, str):
        check_ref(files, 'package', binv, 'bin', a)
    elif isinstance(binv, dict):
        for k, v in binv.items():
            check_ref(files, 'package', v, 'bin:' + str(k), a)
    elif binv is not None:
        a.add('invalid-manifest', 'fail', field='bin')
    if isinstance(pkg.get('directories'), dict) and 'bin' in pkg['directories']:
        a.add('manual-bin-directory', 'warn', field='directories.bin')
    if 'exports' in pkg:
        a.add('manual-exports', 'warn', field='exports')

def audit_wheel(files, inp, a):
    di = sorted({p.split('/')[0] for p in files if '/' in p and p.split('/')[0].endswith('.dist-info')})
    if len(di) != 1:
        a.add('missing-required', 'fail', reason='unique .dist-info', found=di)
        return
    d = di[0]
    meta_p, wheel_p, rec_p = (d + '/METADATA', d + '/WHEEL', d + '/RECORD')
    missing = [p for p in (meta_p, wheel_p, rec_p) if p not in files]
    if missing:
        a.add('missing-required', 'fail', paths=missing)
        return
    try:
        meta = BytesParser(policy=policy.default).parsebytes(files[meta_p])
        name, ver = (meta.get('Name'), meta.get('Version'))
        if not name or not ver:
            raise ValueError
    except Exception:
        a.add('invalid-manifest', 'fail', path=meta_p)
        return
    if inp.get('expected_name') is not None and name != inp['expected_name']:
        a.add('name-mismatch', 'fail', expected=inp['expected_name'], actual=name)
    if ver != inp.get('expected_version'):
        a.add('version-mismatch', 'fail', expected=inp.get('expected_version'), actual=ver)
    try:
        rows = list(csv.reader(io.StringIO(files[rec_p].decode('utf-8'))))
    except Exception:
        a.add('record-mismatch', 'fail', reason='RECORD unreadable')
        return
    covered, saw, sigs = (set(), False, {rec_p + '.jws', rec_p + '.p7s'})
    record_paths = set()
    for row in rows:
        if len(row) != 3:
            a.add('record-mismatch', 'fail', row=row)
            continue
        p, h, s = row
        sp = safe_name(p)
        if sp is None:
            a.add('unsafe-path', 'fail', record=p)
            continue
        if sp in record_paths:
            a.add('record-mismatch', 'fail', path=sp, reason='duplicate row')
            continue
        record_paths.add(sp)
        if sp == rec_p:
            saw = True
            if h or s:
                a.add('record-mismatch', 'fail', reason='special RECORD row')
            continue
        if sp in sigs:
            continue
        covered.add(sp)
        if sp not in files:
            a.add('record-mismatch', 'fail', path=sp, reason='extra row')
            continue
        data = files[sp]
        try:
            ok_size = int(s) == len(data)
        except ValueError:
            ok_size = False
        if not ok_size:
            a.add('record-mismatch', 'fail', path=sp, reason='size')
        if '=' not in h:
            a.add('record-mismatch', 'fail', path=sp, reason='hash')
            continue
        alg, dig = h.split('=', 1)
        if alg == 'sha256':
            got = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode('ascii')
            if got != dig:
                a.add('record-mismatch', 'fail', path=sp, reason='hash')
        elif alg in ('md5', 'sha1', 'sha224'):
            a.add('weak-hash', 'fail', path=sp, alg=alg)
        elif alg in ('sha384', 'sha512', 'sha3_256', 'sha3_384', 'sha3_512', 'blake2b', 'blake2s'):
            a.add('unverified-hash', 'warn', path=sp, alg=alg)
        else:
            a.add('unverified-hash', 'warn', path=sp, alg=alg, reason='algorithm not assessed')
    if not saw:
        a.add('record-mismatch', 'fail', reason='missing special RECORD row')
    missing_cov = sorted(set(files) - {rec_p} - sigs - covered)
    if missing_cov:
        a.add('record-mismatch', 'fail', missing=missing_cov)
    ep = d + '/entry_points.txt'
    if ep in files:
        section, scripts = ('', [])
        for line in files[ep].decode('utf-8', 'replace').splitlines():
            line = line.strip()
            if line.startswith('[') and line.endswith(']'):
                section = line[1:-1]
                continue
            if section == 'console_scripts' and '=' in line and (not line.startswith('#')):
                scripts.append(line.split('=', 1)[1].strip())
        if scripts:
            a.add('manual-runtime-import', 'warn', reason='runtime importability unknown')
        for ref in scripts:
            mod = ref.split(':', 1)[0].strip().split('[', 1)[0].strip()
            base = mod.replace('.', '/')
            if ':' not in ref or not mod:
                a.add('invalid-manifest', 'fail', field='console_scripts')
                continue
            candidates = (base + '.py', base + '/__init__.py')
            prefixes = ('', d.removesuffix('.dist-info') + '.data/purelib/', d.removesuffix('.dist-info') + '.data/platlib/')
            present = any((prefix + candidate in files for prefix in prefixes for candidate in candidates))
            if not present:
                a.add('entrypoint-module-unverified', 'warn', field='console_scripts', module=mod)

def verify_state(files, inp, a):
    for rf in inp.get('required_files', []):
        if rf not in files:
            a.add('missing-required', 'fail', path=rf)
    if inp['kind'] == 'npm':
        audit_npm(files, inp, a)
    else:
        audit_wheel(files, inp, a)

def read_target(path):
    with open(path, 'r', encoding='utf-8') as fh:
        obj = json.load(fh)
    if not isinstance(obj, dict):
        raise ValueError('input')
    for key in ('archive', 'kind', 'expected_version'):
        if key not in obj:
            raise ValueError(key)
    if obj['kind'] not in ('npm', 'wheel'):
        raise ValueError('kind')
    if safe_name(obj['archive']) is None or obj['archive'].endswith('/'):
        raise ValueError('archive')
    for key in ('expected_version', 'expected_name'):
        if key in obj and (not isinstance(obj[key], str) or not obj[key].strip()):
            raise ValueError(key)
    req = obj.get('required_files', [])
    if not isinstance(req, list) or any((safe_name(x) is None for x in req)):
        raise ValueError('required_files')
    return obj

def run_verifier(input_path, inp, a):
    arc = os.path.join(os.path.dirname(os.path.abspath(input_path)), *inp['archive'].split('/'))
    if not os.path.isfile(arc):
        a.add('inaccessible-data', 'error', reason='archive missing or not a file')
        return
    try:
        files = load_tar(arc, a) if inp['kind'] == 'npm' else load_zip(arc, a)
    except PermissionError as e:
        a.add('inaccessible-data', 'error', error=type(e).__name__)
        return
    if files is not None:
        verify_state(files, inp, a)

def emit_report(a):
    return json.dumps({'status': a.status(), 'findings': a.findings}, separators=(',', ':'))

def main(argv=None):
    p = argparse.ArgumentParser(description='Read-only Layer 1 package archive auditor')
    p.add_argument('--input', required=True)
    p.add_argument('--format', choices=('json',), default='json')
    p.add_argument('--dry-run', action='store_true', help='read-only no-op; audit never writes')
    args = p.parse_args(argv)
    a = Audit()
    try:
        inp = read_target(args.input)
    except (OSError, ValueError, UnicodeError, TypeError) as e:
        a.add('inaccessible-data', 'error', error=type(e).__name__)
        print(emit_report(a))
        return 2
    run_verifier(args.input, inp, a)
    print(emit_report(a))
    return a.code()
if __name__ == '__main__':
    sys.exit(main())
