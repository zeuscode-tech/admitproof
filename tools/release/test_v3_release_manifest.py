"""Additional v3 release policy; original seven v2 manifest tests remain byte-identical."""
from pathlib import Path
import tempfile
import unittest
from public_manifest import approved,scan_file

class V3ReleaseManifest(unittest.TestCase):
    def test_only_exact_frozen_hash_file_admitted(self):
        self.assertTrue(approved('qa/eval-v3/oracle-v3.sha256'))
        self.assertFalse(approved('qa/eval-v3/unrelated.sha256'))
        self.assertFalse(approved('backend/data/unapproved.sha256'))
    def test_synthetic_credential_url_exception_scoped_to_transport_test(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'example.txt';p.write_text('https://'+'user:secret'+'@'+'www.example.edu/admissions')
            self.assertEqual(scan_file(p,'backend/tests/test_v3_independent_transport.py'),[])
            self.assertTrue(scan_file(p,'qa/eval-v3/unreviewed.txt'))
