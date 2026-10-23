import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.check_deploy_state_paths import protected_by_deploy_cleanup


class DeployStatePathTests(unittest.TestCase):
    def test_external_state_and_backup_are_safe(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / 'sentinel-api'
            self.assertTrue(protected_by_deploy_cleanup(root.parent / 'state.sqlite3', root))
            self.assertTrue(protected_by_deploy_cleanup(root.parent / 'state.backup.sqlite3', root))

    def test_root_sqlite_and_wal_are_preserved(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / 'sentinel-api'
            self.assertTrue(protected_by_deploy_cleanup(root / 'state.sqlite3', root))
            self.assertTrue(protected_by_deploy_cleanup(root / 'state.sqlite3-wal', root))

    def test_nested_or_unmatched_state_paths_abort_cleanup(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / 'sentinel-api'
            self.assertFalse(protected_by_deploy_cleanup(root / 'data' / 'state.sqlite3', root))
            self.assertFalse(protected_by_deploy_cleanup(root / 'state.db', root))
            self.assertFalse(protected_by_deploy_cleanup(Path('state.db'), root))
            self.assertFalse(protected_by_deploy_cleanup(root.parent / 'other' / '..' / 'sentinel-api' / 'data' / 'state.db', root))
