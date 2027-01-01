"""Render one Edge listing in the checkout. Only the PR action writes to GitHub."""
import asyncio
import os
import re
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from repositoryupdater.applist import parse_app_list
from repositoryupdater.github import GitHub
from repositoryupdater.output import Output
from repositoryupdater.updater import App, Updater


def select(apps, app, addon):
    if app and addon and app != addon:
        raise ValueError("Conflicting app and addon selectors")
    slug = app or addon
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", slug):
        for entry in apps.apps:
            if entry.repository_target == slug:
                return entry
    raise ValueError("Specify a single registered app slug")


def apply_files(root, slug, files):
    directory = root / slug
    for name in files:
        path = root / name
        if (directory.is_symlink() or ".." in Path(name).parts
                or not path.resolve().is_relative_to(directory.resolve())
                or path.is_symlink()):
            raise ValueError("Unexpected path in app listing")
    for name, content in files.items():
        path = root / name
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)


def published_version(latest, version, sha):
    """Match the image verified by Voluspa CI to the exact source being rendered."""
    base = str(latest.config["version"])
    if not version and not sha and base in {"dev", "0.6.0"}:
        return latest  # Existing SHA-tagged build during the rollout.
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", base) or not re.fullmatch(
            re.escape(base) + r"-dev\.[1-9][0-9]*", version):
        raise ValueError("Expected the published Voluspa Edge version for this manifest")
    if sha != latest.version.commit.sha:
        raise ValueError("Stale Voluspa build: source main has changed")
    return replace(latest, version=replace(latest.version, version=version))


async def render(root, github, repository, app, addon, build="", sha=""):
    apps = parse_app_list(".addons.yml", (root / ".addons.yml").read_bytes())
    entry = select(apps, app, addon)
    item = App(entry=entry, updating=True)
    updater = Updater(github=github, output=Output(), repository_name=repository, dry_run=True)
    source = await github.repository(entry.repository)
    # Use only the renderer from the pinned upstream release. Its normal run()
    # commits directly to the default branch. The renderer needs local paths
    # to identify stale translations and files removed by the source app.
    await updater._load_latest(item, source, apps.channel)
    if item.target == "voluspa":
        item.latest = published_version(item.latest, build, sha)
    current = {p.relative_to(root).as_posix() for p in (root / item.target).rglob("*") if p.is_file()}
    context = SimpleNamespace(app_list=apps, blobs=current)
    files = await updater._app_files(item, item.latest, context)
    apply_files(root, item.target, files)
    version = item.latest.version
    return dict(app=item.target, version=version.version,
                source=f"https://github.com/{entry.repository}/commit/{version.commit.sha}")


async def main():
    async with GitHub(token=os.environ["GH_TOKEN"], request_timeout=30) as github:
        result = await render(Path.cwd(), github, os.environ["GITHUB_REPOSITORY"],
                              os.environ.get("APP", ""), os.environ.get("ADDON", ""),
                              os.environ.get("EDGE_VERSION", ""), os.environ.get("SOURCE_SHA", ""))
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        for key, value in result.items():
            print(f"{key}={value}", file=output)


if __name__ == "__main__":
    asyncio.run(main())
