from pathlib import Path
import struct
import gzip
import json
import tempfile
import unittest
import zlib

from public_manifest import approved, inventory, png_findings, scan_file


def chunk(kind, data):
    return struct.pack('>I', len(data))+kind+data+struct.pack('>I', zlib.crc32(kind+data)&0xffffffff)


class PublicManifestTests(unittest.TestCase):
    def test_excludes_private_runtime_and_archives(self):
        for item in ('backend/.env', 'frontend/.env.local', 'backend/data/catalog.sqlite3', 'frontend/node_modules/anything.js', 'qa/.ssh/id_rsa', 'qa/demo.mp4', 'qa/unapproved.zip', 'qa/site.pdf', 'tools/provider.pem'):
            self.assertFalse(approved(item), item)
        for item in ('frontend/.env.example', 'backend/data/catalog.json', '.github/workflows/ci.yml', 'qa/test.png', 'qa/verified.log'):
            self.assertTrue(approved(item), item)

    def test_reports_types_not_content(self):
        sample = 'gh'+'p_'+'a'*40
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'artifact.txt'; p.write_text(sample)
            findings = scan_file(p, 'qa/artifact.txt')
            self.assertTrue(any('github-token' in f for f in findings))
            self.assertFalse(any(sample in f for f in findings))

    def test_exact_security_fixture_exception_not_general(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'fixture.txt'
            p.write_text('qa-example.invalid'+'@'+'example.invalid')
            self.assertEqual(scan_file(p, 'qa/independent-api-qa.py'), [])
            self.assertTrue(scan_file(p, 'qa/artifact.txt'))

    def test_png_metadata_trailing_and_checksum_refused(self):
        signature = b'\x89PNG\r\n\x1a\n'
        simple = signature + chunk(b'IDAT', b'dummy') + chunk(b'IEND', b'')
        self.assertEqual(png_findings(simple, 'qa/test.png'), [])
        self.assertTrue(png_findings(simple+b'junk', 'qa/test.png'))
        self.assertTrue(png_findings(signature+chunk(b'tEXt', b'metadata')+chunk(b'IEND', b''), 'qa/test.png'))
        self.assertTrue(png_findings(simple[:-1]+b'\x00','qa/test.png'))

    def test_ci_raw_gzip_checked_after_decompression(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'v2-raw.json.gz'
            p.write_bytes(gzip.compress(json.dumps([{'input': 'synthetic'}]).encode()))
            self.assertEqual(scan_file(p, 'v2-raw.json.gz'), [])
            p.write_bytes(gzip.compress(json.dumps([{'input': 'gh'+'p_'+'a'*40}]).encode()))
            self.assertTrue(scan_file(p, 'v2-raw.json.gz'))
            self.assertTrue(scan_file(p, 'unexpected-archive.gz'))

    def test_wrong_root_and_unapproved_file_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(SystemExit):
                inventory(root, False)
            for file in ('README.md','LICENSE','THIRD_PARTY_NOTICES.md','backend/requirements.lock','frontend/package-lock.json'):
                p=root/file;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('safe')
            (root/'unrelated.txt').write_text('must not publish')
            with self.assertRaises(SystemExit):
                inventory(root, False)

    def test_symlinks_not_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); file=root/'real.txt';file.write_text('safe')
            link=root/'link.txt';link.symlink_to(file)
            self.assertTrue(scan_file(link,'qa/link.txt'))


if __name__ == '__main__':
    unittest.main()
