import hashlib
import importlib.util
import sys
import json
import os
import shutil
import stat
import tempfile
import unittest
import zipfile
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_cli():
    cli_path = Path(__file__).resolve().parent.parent / 'cli' / 'open_skills_cli.py'
    spec = importlib.util.spec_from_file_location('open_skills_cli_under_test', cli_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Unable to load CLI from {cli_path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cli = _load_cli()


class CLIIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='skillhall-cli-test-'))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.dest = self.tmp / 'skills'
        self.lock = self.tmp / '.skills-lock.json'
        self.catalog = self.tmp / 'catalog.json'
        self.catalog.write_text('{}', encoding='utf-8')
        self.archives = self.tmp / 'archives'
        self.archives.mkdir()

    @contextmanager
    def cli_env(self, skills, fail_save=False):
        self.catalog.write_text(json.dumps({"skills": skills}), encoding="utf-8")
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            if fail_save:
                with patch.object(cli, "_save_lockfile", side_effect=OSError("simulated save failure")):
                    yield
            else:
                yield

    def install(self, skills, *extra):
        args = [
            'install',
            '--catalog', str(self.catalog),
            '--dest', str(self.dest),
            '--lockfile', str(self.lock),
            *extra,
            'acme/demo',
        ]
        with self.cli_env(skills):
            return cli.main(args)

    def verify(self, skills, *extra):
        args = ['verify', '--lockfile', str(self.lock), *extra]
        with self.cli_env(skills):
            return cli.main(args)

    def make_archive(self, filename, top, files, extra_entries=None):
        archive_path = self.archives / filename
        with zipfile.ZipFile(archive_path, 'w') as zf:
            zf.writestr(top + '/', b'')
            for relative, data in files.items():
                zf.writestr(top + '/' + relative, data)
            for entry_name, data, mode in extra_entries or []:
                info = zipfile.ZipInfo(entry_name)
                info.external_attr = mode << 16
                zf.writestr(info, data)
        return archive_path

    def make_skill(self, archive_path, name='demo', version='1.0.0', sid=None, skill_md_pin=None):
        archive_sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        with zipfile.ZipFile(archive_path) as zf:
            skill_md = zf.read(name + '/SKILL.md')
        actual_skill_md_sha = _sha(skill_md)
        if skill_md_pin is None:
            skill_md_pin = actual_skill_md_sha
        return {
            'id': sid or ('acme/' + name),
            'name': name,
            'domain': 'acme',
            'version': version,
            'archive_sha256': archive_sha,
            'skill_md_sha256': skill_md_pin,
            'skill_sha256': actual_skill_md_sha,
            'archive_url': str(archive_path),
            'source': str(self.catalog),
            'catalog': str(self.catalog),
        }

    def read_lock(self):
        return json.loads(self.lock.read_text(encoding='utf-8'))

    def write_lock(self, lock):
        self.lock.write_text(json.dumps(lock, indent=2), encoding='utf-8')

    def test_verify_detects_modified_missing_extra_and_symlink(self):
        audit_v1 = b'audit-v1'
        archive = self.make_archive(
            'demo.zip',
            'demo',
            {
                'SKILL.md': b'# Demo',
                'scripts/audit.py': audit_v1,
            },
        )
        skill = self.make_skill(archive)
        self.assertEqual(self.install([skill]), 0)
        self.assertEqual(self.install([skill]), 0)
        self.assertEqual(self.verify([skill]), 0)
        entry = self.read_lock()['skills'][skill['id']]
        self.assertIn('scripts/audit.py', entry['files'])
        audit = self.dest / 'demo' / 'scripts' / 'audit.py'
        audit.write_bytes(b'tampered')
        self.assertEqual(self.verify([skill]), 1)
        audit.write_bytes(audit_v1)
        self.assertEqual(self.verify([skill]), 0)
        extra = self.dest / 'demo' / 'scripts' / 'extra.txt'
        extra.write_text('extra', encoding='utf-8')
        self.assertEqual(self.verify([skill]), 1)
        extra.unlink()
        self.assertEqual(self.verify([skill]), 0)
        audit.unlink()
        self.assertEqual(self.verify([skill]), 1)
        audit.write_bytes(audit_v1)
        self.assertEqual(self.verify([skill]), 0)
        link = self.dest / 'demo' / 'scripts' / 'link.py'
        try:
            os.symlink('SKILL.md', link)
        except (OSError, NotImplementedError):
            return
        self.assertEqual(self.verify([skill]), 1)
        link.unlink()
        self.assertEqual(self.verify([skill]), 0)

    def test_pin_changes_require_upgrade_and_bad_pin_preserves_install(self):
        audit_v1 = b'audit-v1'
        archive_v1 = self.make_archive(
            'v1.zip',
            'demo',
            {
                'SKILL.md': b'# v1',
                'scripts/audit.py': audit_v1,
            },
        )
        skill_v1 = self.make_skill(archive_v1, version='1.0.0')
        self.assertEqual(self.install([skill_v1]), 0)
        original_lock = self.lock.read_bytes()
        original_skill_md = (self.dest / 'demo' / 'SKILL.md').read_bytes()
        archive_v2 = self.make_archive(
            'v2.zip',
            'demo',
            {
                'SKILL.md': b'# v2',
                'scripts/audit.py': b'audit-v2',
            },
        )
        skill_v2 = self.make_skill(archive_v2, version='2.0.0', sid=skill_v1['id'])
        self.assertEqual(self.install([skill_v2]), 1)
        self.assertEqual(self.lock.read_bytes(), original_lock)
        self.assertEqual((self.dest / 'demo' / 'SKILL.md').read_bytes(), original_skill_md)
        bad_skill_pin = self.make_skill(
            archive_v2,
            version='2.0.0',
            sid=skill_v1['id'],
            skill_md_pin='0' * 64,
        )
        self.assertEqual(self.install([bad_skill_pin], '--upgrade'), 1)
        self.assertEqual(self.lock.read_bytes(), original_lock)
        self.assertEqual((self.dest / 'demo' / 'SKILL.md').read_bytes(), original_skill_md)
        self.assertEqual(self.verify([skill_v1]), 0)
        self.assertEqual(self.install([skill_v2], '--upgrade'), 0)
        self.assertEqual((self.dest / 'demo' / 'SKILL.md').read_bytes(), b'# v2')
        self.assertEqual(self.verify([skill_v2]), 0)

    def test_legacy_lock_without_inventory_requires_archive_or_fails(self):
        audit_v1 = b'audit-v1'
        archive = self.make_archive(
            'demo.zip',
            'demo',
            {
                'SKILL.md': b'# Demo',
                'scripts/audit.py': audit_v1,
            },
        )
        skill = self.make_skill(archive)
        self.assertEqual(self.install([skill]), 0)
        lock = self.read_lock()
        entry = lock['skills'][skill['id']]
        entry.pop('files', None)
        self.write_lock(lock)
        self.assertEqual(self.verify([skill]), 0)
        audit = self.dest / 'demo' / 'scripts' / 'audit.py'
        audit.write_bytes(b'changed')
        self.assertEqual(self.verify([skill]), 1)
        audit.write_bytes(audit_v1)
        self.assertEqual(self.verify([skill]), 0)
        extra = self.dest / 'demo' / 'extra.txt'
        extra.write_text('extra', encoding='utf-8')
        self.assertEqual(self.verify([skill]), 1)
        extra.unlink()
        entry.pop('catalog', None)
        entry.pop('source', None)
        self.write_lock(lock)
        self.assertEqual(self.verify([skill]), 1)

    def test_failed_lockfile_save_rolls_back_previous_install(self):
        audit_v1 = b'audit-v1'
        archive_v1 = self.make_archive(
            'v1.zip',
            'demo',
            {
                'SKILL.md': b'# v1',
                'scripts/audit.py': audit_v1,
            },
        )
        skill_v1 = self.make_skill(archive_v1, version='1.0.0')
        self.assertEqual(self.install([skill_v1]), 0)
        original_lock = self.lock.read_bytes()
        archive_v2 = self.make_archive(
            'v2.zip',
            'demo',
            {
                'SKILL.md': b'# v2',
                'scripts/audit.py': b'audit-v2',
            },
        )
        skill_v2 = self.make_skill(archive_v2, version='2.0.0', sid=skill_v1['id'])
        args = [
            'install',
            '--catalog', str(self.catalog),
            '--dest', str(self.dest),
            '--lockfile', str(self.lock),
            '--upgrade',
            'acme/demo',
        ]
        with self.cli_env([skill_v2], fail_save=True):
            rc = cli.main(args)
        self.assertEqual(rc, 1)
        self.assertEqual(self.lock.read_bytes(), original_lock)
        self.assertEqual((self.dest / 'demo' / 'SKILL.md').read_bytes(), b'# v1')
        self.assertEqual((self.dest / 'demo' / 'scripts' / 'audit.py').read_bytes(), audit_v1)
        self.assertEqual(self.verify([skill_v1]), 0)

    def test_rejects_other_root_traversal_symlink_and_collisions(self):
        other = self.make_archive(
            'other.zip',
            'demo',
            {'SKILL.md': b'# Demo'},
            [('other/evil.txt', b'evil', 0)],
        )
        self.assertEqual(self.install([self.make_skill(other)]), 1)
        self.assertFalse((self.dest / 'demo').exists())
        self.assertFalse(self.lock.exists())
        traversal = self.make_archive(
            'traversal.zip',
            'demo',
            {'SKILL.md': b'# Demo'},
            [('demo/../evil.txt', b'evil', 0)],
        )
        self.assertEqual(self.install([self.make_skill(traversal)]), 1)
        self.assertFalse((self.tmp / 'evil.txt').exists())
        self.assertFalse((self.dest / 'demo').exists())
        symlink = self.make_archive(
            'symlink.zip',
            'demo',
            {'SKILL.md': b'# Demo'},
            [('demo/link', b'SKILL.md', stat.S_IFLNK | 0o777)],
        )
        self.assertEqual(self.install([self.make_skill(symlink)]), 1)
        self.assertFalse((self.dest / 'demo').exists())
        collision = self.make_archive(
            'collision.zip',
            'demo',
            {'SKILL.md': b'# Demo'},
            [('demo/SKILL.md/child.txt', b'child', 0)],
        )
        self.assertEqual(self.install([self.make_skill(collision)]), 1)
        self.assertFalse((self.dest / 'demo').exists())


    def test_explicit_source_verification_and_local_pinned_install(self):
        v1 = self.make_skill(self.make_archive("v1.zip", "demo", {"SKILL.md": b"v1", "scripts/audit.py": b"original"}))
        self.assertEqual(self.install([v1]), 0)
        v2 = self.make_skill(self.make_archive("v2.zip", "demo", {"SKILL.md": b"v2", "scripts/audit.py": b"changed"}), version="2.0.0")
        # A newer catalog does not invalidate the locally pinned package.
        self.assertEqual(self.verify([v2]), 0)
        self.assertEqual(self.verify([v2], "--catalog", str(self.catalog)), 1)
        self.assertEqual(self.verify([v1], "--catalog", str(self.catalog)), 0)

    def test_unmanaged_directory_and_case_collision(self):
        archive = self.make_archive("v1.zip", "demo", {"SKILL.md": b"v1"})
        skill = self.make_skill(archive)
        unmanaged = self.dest / "demo"
        unmanaged.mkdir(parents=True)
        note = unmanaged / "user-note.txt"
        note.write_text("keep", encoding="utf-8")
        self.assertEqual(self.install([skill]), 1)
        self.assertEqual(note.read_text(encoding="utf-8"), "keep")
        note.unlink()
        unmanaged.rmdir()
        collision = self.make_archive("case.zip", "demo", {"SKILL.md": b"v1", "scripts/audit.py": b"a", "Scripts/other.py": b"b"})
        self.assertEqual(self.install([self.make_skill(collision)]), 1)
        self.assertFalse(unmanaged.exists())

    def test_active_install_guard_preserves_existing_state(self):
        skill = self.make_skill(self.make_archive("v1.zip", "demo", {"SKILL.md": b"v1"}))
        self.dest.mkdir()
        guard = self.dest / ".skillhall-installing"
        guard.write_text("another process", encoding="utf-8")
        self.assertEqual(self.install([skill]), 1)
        self.assertEqual(guard.read_text(encoding="utf-8"), "another process")
        self.assertFalse((self.dest / "demo").exists())
        self.assertFalse(self.lock.exists())

if __name__ == '__main__':
    unittest.main()