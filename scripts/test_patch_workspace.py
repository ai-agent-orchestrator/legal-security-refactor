import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from patch_workspace import REPO, Project, Workspace, git


class PatchWorkspaceTest(unittest.TestCase):
    def setUp(self):
        scratch = REPO / ".work"
        scratch.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.integrations = self.repo / "integrations"
        self.integrations.mkdir(parents=True)
        self.projects = (
            self.fixture("spring", "backend/guardrail-ready-policy-checker"),
            self.fixture("fastapi", "", (("overlay.py", "app/overlay.py"),)),
        )
        self.workspace = Workspace(self.repo, self.repo / ".work", self.projects)

    def fixture(self, name, relative, overlays=()):
        source = self.root / name
        source.mkdir()
        git(source, "init", "-q")
        git(source, "config", "core.autocrlf", "false")
        project_root = source / relative
        project_root.mkdir(parents=True, exist_ok=True)
        target = project_root / "base.txt"
        target.write_bytes(b"upstream\n")
        git(source, "add", "--all")
        git(source, "-c", "user.name=Test", "-c", "user.email=test@example.test",
            "commit", "-qm", "Initial file")
        revision = git(source, "rev-parse", "HEAD", capture=True).decode().strip()
        project = Project(name, str(source), revision, f"{name}.patch", relative, overlays)
        target.write_bytes(b"integration\n")
        git(source, "add", "--all")
        args = ["--relative=" + relative] if relative else []
        patch = git(source, "-c", "core.abbrev=7", "diff", "--cached",
                    "--no-color", "--no-ext-diff", *args, capture=True)
        (self.integrations / project.patch).write_bytes(patch)
        for overlay, _ in overlays:
            (self.integrations / overlay).write_bytes(b"# overlay\n")
        return project

    def test_check_regenerates_both_patches_byte_identical(self):
        self.workspace.check()
        self.assertFalse(self.workspace.root.exists())

    def test_save_excludes_overlay_files(self):
        fastapi = self.projects[1]
        overlays = (*fastapi.overlays, ("policy.py", "app/policy.py"),
                    ("ontology.json", "fixtures/rag/ontology.json"))
        for source, _ in overlays[1:]:
            (self.integrations / source).write_bytes(b"# extra overlay\n")
        workspace = Workspace(self.repo, self.workspace.root,
                              (self.projects[0], replace(fastapi, overlays=overlays)))
        workspace.init()
        baseline = (self.integrations / fastapi.patch).read_bytes()
        for source, target in overlays:
            changed = f"# changed {source}\n".encode()
            (workspace.root / fastapi.name / target).write_bytes(changed)
        workspace.save()
        self.assertEqual((self.integrations / fastapi.patch).read_bytes(), baseline)
        for source, _ in overlays:
            self.assertEqual((self.integrations / source).read_bytes(),
                             f"# changed {source}\n".encode())


if __name__ == "__main__":
    unittest.main()
