import os
import shutil
import subprocess
import tempfile
import unittest as ut

from openpilot.system.updated import updated


def _git_repo(path: str, content: str) -> None:
  os.makedirs(path, exist_ok=True)
  env = {**os.environ, "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
  subprocess.run(["git", "init", "-q"], cwd=path, check=True, env=env)
  subprocess.run(["git", "config", "user.email", "t@t"], cwd=path, check=True, env=env)
  subprocess.run(["git", "config", "user.name", "t"], cwd=path, check=True, env=env)
  with open(os.path.join(path, "f"), "w") as f:
    f.write(content)
  subprocess.run(["git", "add", "f"], cwd=path, check=True, env=env)
  subprocess.run(["git", "commit", "-qm", content], cwd=path, check=True, env=env)


class TestRemoveStaleFinalized(ut.TestCase):
  def _patch(self, base, finalized):
    self._orig = (updated.BASEDIR, updated.FINALIZED)
    updated.BASEDIR, updated.FINALIZED = base, finalized

  def tearDown(self):
    updated.BASEDIR, updated.FINALIZED = self._orig

  def test_removes_duplicate_finalized(self):
    with tempfile.TemporaryDirectory() as d:
      base, finalized = os.path.join(d, "base"), os.path.join(d, "finalized")
      _git_repo(base, "same")
      shutil.copytree(base, finalized)
      self._patch(base, finalized)
      updated.remove_stale_finalized()
      self.assertFalse(os.path.exists(finalized))

  def test_keeps_newer_finalized(self):
    with tempfile.TemporaryDirectory() as d:
      base, finalized = os.path.join(d, "base"), os.path.join(d, "finalized")
      _git_repo(base, "old")
      _git_repo(finalized, "new")
      self._patch(base, finalized)
      updated.remove_stale_finalized()
      self.assertTrue(os.path.isdir(finalized))

  def test_noop_without_finalized(self):
    with tempfile.TemporaryDirectory() as d:
      base = os.path.join(d, "base")
      _git_repo(base, "only")
      self._patch(base, os.path.join(d, "finalized"))
      updated.remove_stale_finalized()


class TestRolledBackCommit(ut.TestCase):
  def test_marker(self):
    with tempfile.TemporaryDirectory() as d:
      orig = updated.STAGING_ROOT
      updated.STAGING_ROOT = d
      try:
        self.assertIsNone(updated.rolled_back_commit())
        with open(os.path.join(d, "rolled_back_commit"), "w") as f:
          f.write("abc1234\n")
        self.assertEqual(updated.rolled_back_commit(), "abc1234")
      finally:
        updated.STAGING_ROOT = orig


if __name__ == "__main__":
  ut.main()
