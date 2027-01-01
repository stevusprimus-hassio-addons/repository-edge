import io
import tarfile
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock

import yaml
from repositoryupdater.github import Commit, GitHub

from render import apply_files, render


class EdgeTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / ".addons.yml").write_bytes(Path(".addons.yml").read_bytes())
        self.github = AsyncMock(spec=GitHub)
        self.github.releases.return_value = []
        self.github.latest_commit.return_value = Commit(
            sha="abc123de" * 8, date=datetime.now(timezone.utc), message="Test update")

    async def test_one_listing(self):
        for slug, legacy in [("voluspa", False), ("questdb", True)]:
            config = f"name: Test\nslug: {slug}\ndescription: Test\nversion: dev\n".encode()
            self.github.file.side_effect = lambda repo, path, ref: config if path.endswith(".yaml") else None
            archive = io.BytesIO()
            with tarfile.open(fileobj=archive, mode="w:gz") as tar:
                doc = tarfile.TarInfo(f"source/{slug}/DOCS.md")
                doc.size = 4
                tar.addfile(doc, io.BytesIO(b"docs"))
            self.github.tarball.return_value = archive.getvalue()
            stale = self.root / slug / "translations" / "old.yaml"
            stale.parent.mkdir(parents=True)
            stale.touch()
            other = self.root / "codeproject-ai-server"
            other.mkdir(exist_ok=True)
            (other / "DOCS.md").write_bytes(b"keep")
            args = ("", slug) if legacy else (slug, "")
            result = await render(self.root, self.github, "org/edge", *args)
            self.assertEqual(result["app"], slug)
            self.assertEqual(result["version"], "abc123d")
            self.assertFalse(stale.exists())
            self.assertEqual((other / "DOCS.md").read_bytes(), b"keep")
            self.assertEqual((self.root / slug / "DOCS.md").read_bytes(), b"docs")
            manifest = yaml.safe_load((self.root / slug / "config.yaml").read_bytes())
            self.assertEqual(manifest["version"], "abc123d")
            self.assertTrue(manifest["image"].endswith("/" + slug + "/{arch}"))
            before = self.snapshot()
            await render(self.root, self.github, "org/edge", *args)
            self.assertEqual(before, self.snapshot())
        self.github.commit_files.assert_not_called()

    async def test_published_voluspa_build(self):
        config = b"name: Voluspa\nslug: voluspa\ndescription: Test\nversion: 0.6.4\n"
        self.github.file.side_effect = lambda repo, path, ref: config if path.endswith(".yaml") else None
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz"):
            pass
        self.github.tarball.return_value = archive.getvalue()
        args = (self.root, self.github, "org/edge", "voluspa", "")
        sha = self.github.latest_commit.return_value.sha
        for version, revision in [("", ""), ("0.6.4-dev.42", "wrong"), ("0.6.3-dev.42", sha),
                                  ("0.6.4-dev.0", sha), ("0.6.4-dev.42\nextra=true", sha)]:
            with self.assertRaises(ValueError):
                await render(*args, version, revision)
        self.assertFalse((self.root / "voluspa").exists())
        result = await render(*args, "0.6.4-dev.42", sha)
        self.assertEqual(result["version"], "0.6.4-dev.42")
        self.assertTrue(result["source"].endswith(sha))
        listing = yaml.safe_load((self.root / "voluspa/config.yaml").read_bytes())
        self.assertEqual(listing["version"], result["version"])

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    async def test_invalid_selector(self):
        for args in [("", ""), ("unknown", ""), ("voluspa", "questdb"), ("../questdb", "")]:
            with self.assertRaises(ValueError):
                await render(self.root, self.github, "org/edge", *args)
        self.github.repository.assert_not_called()

    def test_outside_listing(self):
        with self.assertRaises(ValueError):
            apply_files(self.root, "voluspa", {"voluspa/../.addons.yml": None})
        self.assertTrue((self.root / ".addons.yml").exists())
