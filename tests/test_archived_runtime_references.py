from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import audit_archived_runtime_references as audit


class ArchiveReferenceTests(unittest.TestCase):
    def test_ledger_reconciles_without_storage_access(self):
        ledger, fields = audit.historical()
        self.assertEqual(len(ledger["receipts"]), 112)
        self.assertEqual(len({r["source_sha256"] for r in ledger["receipts"]}), 71)
        self.assertEqual(sum(fields["counts"].values()), 1433)

    def test_refuse_other_seal_before_reading_members(self):
        with TemporaryDirectory() as folder, patch.object(audit.tarfile, "open") as opener:
            path = Path(folder) / "runtime.tar"
            path.write_bytes(b"other")
            with self.assertRaises(ValueError):
                audit.scan(path)
            opener.assert_not_called()
