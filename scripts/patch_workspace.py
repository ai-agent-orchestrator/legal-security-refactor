"""Edit and verify the integration patches against their pinned upstreams."""

import argparse
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory


REPO = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Project:
    name: str
    source: str
    revision: str
    patch: str
    relative: str = ""
    overlays: tuple[tuple[str, str], ...] = ()


PROJECTS = (
    Project(
        "spring",
        "https://github.com/ai-agent-orchestrator/legal-ai-intake-system.git",
        "6c0be1a36fe94fe52cadfbe8043020173624253a",
        "spring_guidance.patch",
        "backend/guardrail-ready-policy-checker",
        overlays=(
            ("pii_patterns.json", "backend/guardrail-ready-policy-checker/src/main/resources/pii_patterns.json"),
        ),
    ),
    Project(
        "fastapi",
        "https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab.git",
        "c351a6511a6a020919702ec5995c1f65c18386bf",
        "legal_rag.patch",
        overlays=(
            ("legal_rag.py", "app/services/legal_rag.py"),
            ("reference_policy.py", "app/security/reference_policy.py"),
            ("legal_ontology.json", "fixtures/rag/ontology.json"),
        ),
    ),
)


def git(cwd, *args, capture=False):
    return subprocess.run(
        ["git", "-c", f"safe.directory={cwd.resolve().as_posix()}", *args],
        cwd=cwd,
        check=True,
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def test_fastapi(path, integrations):
    mirror = path / "packages/intake_guard"
    mirror_files = (
        mirror / "pyproject.toml",
        mirror / "src/intake_guard/policy_core.py",
        mirror / "src/intake_guard/marketing_core.py",
    )
    original = {file: file.read_bytes() for file in mirror_files}
    def run(*command):
        subprocess.run(command, cwd=path, check=True)

    try:
        run("uv", "sync", "--locked")
        run("uv", "run", "--no-sync", "python", "-m", "unittest", "discover", "-s",
            str(integrations), "-p", "test_*.py")
        run("uv", "run", "--no-sync", "python", "scripts/sync_intake_guard.py")
        with TemporaryDirectory(prefix="intake-guard-", dir=path.parent) as directory:
            package = Path(directory) / "intake_guard"
            shutil.copytree(mirror, package)
            run("uv", "pip", "install", "--no-deps", str(package))
        run("uv", "run", "--no-sync", "python", "-m", "pytest", "-q", "-m", "not nemo",
            "--ignore=tests/rag", "--ignore=tests/test_rag_b03_b05.py")
    finally:
        for file, contents in original.items():
            if file.read_bytes() != contents:
                file.write_bytes(contents)


class Workspace:
    def __init__(self, repo, root, projects=PROJECTS):
        self.repo = repo
        self.integrations = repo / "integrations"
        self.root = root
        self.projects = projects

    def path_for(self, project):
        return self.root / project.name

    def require_revision(self, project):
        path = self.path_for(project)
        if not (path / ".git").is_dir():
            raise ValueError(f"{path} is missing a checkout. Run init first.")
        actual = git(path, "rev-parse", "HEAD", capture=True).decode().strip()
        if actual != project.revision:
            raise ValueError(f"{path} is at {actual}. Expected {project.revision}.")

    def init(self):
        self.root.mkdir(parents=True, exist_ok=True)
        for project in self.projects:
            path = self.path_for(project)
            if path.exists():
                self.require_revision(project)
                continue
            with TemporaryDirectory(prefix="c-", dir=self.root) as directory:
                stage = Path(directory) / project.name
                source = Path(project.source)
                source_arg = project.source
                if source.is_dir():
                    # Bundle transport also works on Windows without a Unix shell.
                    source = source.resolve()
                    bundle = Path(directory) / "source.bundle"
                    git(source, "bundle", "create", str(bundle), "--all")
                    source_arg = str(bundle)
                git(self.root, "clone", "--no-checkout", source_arg, str(stage))
                git(stage, "config", "core.autocrlf", "false")
                if os.name == "nt":
                    git(stage, "config", "core.longpaths", "true")
                git(stage, "checkout", "--detach", project.revision)
                for source, target in project.overlays:
                    (stage / target).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(self.integrations / source, stage / target)
                if project.overlays:
                    entries = "".join(f"\n/{target}\n" for _, target in project.overlays)
                    with (stage / ".git/info/exclude").open("ab") as exclude:
                        exclude.write(entries.encode())
                patch = self.integrations / project.patch
                if patch.stat().st_size:
                    relative = [f"--directory={project.relative}"] if project.relative else []
                    git(stage, "apply", *relative, str(patch))
                stage.rename(path)

    def render_patch(self, project):
        self.require_revision(project)
        path = self.path_for(project)
        git(path, "add", "-A")
        relative = [f"--relative={project.relative}"] if project.relative else []
        exclude = ["--", *(f":(top,exclude,literal){target}" for _, target in project.overlays)]
        return git(
            path, "-c", "core.abbrev=7", "diff", "--cached", "--no-color",
            "--no-ext-diff", *relative, *exclude, capture=True,
        )

    def save(self):
        files = {}
        for project in self.projects:
            files[self.integrations / project.patch] = self.render_patch(project)
            for source, target in project.overlays:
                files[self.integrations / source] = (self.path_for(project) / target).read_bytes()
        for path, contents in files.items():
            if path.read_bytes() != contents:
                path.write_bytes(contents)

    def check(self):
        with TemporaryDirectory(prefix="patch-check-", dir=self.repo) as directory:
            fresh = Workspace(self.repo, Path(directory), self.projects)
            fresh.init()
            for project in self.projects:
                if fresh.render_patch(project) != (self.integrations / project.patch).read_bytes():
                    raise ValueError(f"{project.patch} differs after regeneration. Run save.")
                print(f"{project.patch} identical")

    def test(self, target):
        for project in self.projects:
            if target not in ("all", project.name):
                continue
            self.require_revision(project)
            path = self.path_for(project) / project.relative
            if project.name == "spring":
                wrapper = path / ("gradlew.bat" if os.name == "nt" else "gradlew")
                subprocess.run([str(wrapper), "--no-daemon", "test"], cwd=path, check=True)
            else:
                test_fastapi(path, self.integrations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for project in PROJECTS:
        parser.add_argument(f"--source-{project.name}", default=project.source)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "save", "check"):
        commands.add_parser(command)
    commands.add_parser("test").add_argument("target", choices=("fastapi", "spring", "all"))
    args = parser.parse_args()
    projects = tuple(
        replace(project, source=getattr(args, f"source_{project.name}"))
        for project in PROJECTS
    )
    workspace = Workspace(REPO, REPO / ".work", projects)
    try:
        if args.command == "test":
            workspace.test(args.target)
        else:
            getattr(workspace, args.command)()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
