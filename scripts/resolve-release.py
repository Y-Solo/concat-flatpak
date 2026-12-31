#!/usr/bin/env python3
"""Resolve the latest Concat release and update the Flatpak manifest.

Source of truth: the GitHub API for jub0t/Concat releases/latest (non-draft,
non-prerelease). The release assets carry a SHA-256 digest; when absent, the
release's SHA256SUMS asset is used as a fallback. When the version changes (or
--force is passed), rewrite the managed extra-data block of the manifest,
VERSION and the AppStream release entry in metainfo.xml.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.request

API_URL = "https://api.github.com/repos/jub0t/Concat/releases/latest"
BEGIN = "      # BEGIN concat-deb"
END = "      # END concat-deb"
ARCH_ASSETS = (
    ("x86_64", "linux-x86_64.deb"),
    ("aarch64", "linux-aarch64.deb"),
)


def set_output(key: str, value: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{key}={value}\n")
    print(f"{key}={value}")


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "concat-flatpak-publisher"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def fetch_json(url: str) -> dict:
    return json.loads(fetch_bytes(url).decode("utf-8"))


def sha_from_sums(sums_text: str, name: str) -> str:
    for line in sums_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == name:
            digest = parts[0].lower()
            if re.fullmatch(r"[0-9a-f]{64}", digest):
                return digest
    raise SystemExit(f"resolve-release: {name} not found in SHA256SUMS")


def render_sources(version: str, assets: dict, sums_url: str | None) -> str:
    sums_text = None
    lines = [
        BEGIN,
        "      # Managed by scripts/resolve-release.py from the publish workflow: official",
        "      # Concat Linux .deb assets, URL + SHA-256 + size pinned.",
    ]
    for arch, suffix in ARCH_ASSETS:
        name = f"Concat-{version}-{suffix}"
        asset = assets.get(name)
        if not asset:
            raise SystemExit(f"resolve-release: missing release asset {name}")
        url = asset.get("browser_download_url", "")
        size = asset.get("size")
        digest = asset.get("digest") or ""
        sha = digest.split(":", 1)[1] if digest.startswith("sha256:") else ""
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            if sums_text is None:
                if not sums_url:
                    raise SystemExit("resolve-release: no digest and no SHA256SUMS asset")
                sums_text = fetch_bytes(sums_url).decode("utf-8", "replace")
            sha = sha_from_sums(sums_text, name)
        if not url.startswith("https://") or not isinstance(size, int) or size <= 0:
            raise SystemExit(f"resolve-release: invalid asset metadata for {name}")
        lines += [
            "      - type: extra-data",
            "        filename: concat.deb",
            "        only-arches:",
            f"          - {arch}",
            f"        url: {url}",
            f"        sha256: {sha}",
            f"        size: {size}",
        ]
    lines.append(END)
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default="io.github.ysolo.Concat.yml")
    parser.add_argument("--version-file", default="VERSION")
    parser.add_argument("--metainfo", default="io.github.ysolo.Concat.metainfo.xml")
    parser.add_argument("--api-url", default=API_URL)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    release = fetch_json(args.api_url)
    if release.get("draft") or release.get("prerelease"):
        raise SystemExit("resolve-release: latest release is a draft/prerelease")
    tag = str(release.get("tag_name", "")).strip()
    version = tag[1:] if tag.startswith("v") else tag
    if not re.fullmatch(r"[0-9A-Za-z._+-]+", version):
        raise SystemExit(f"resolve-release: invalid version: {tag!r}")

    assets = {a.get("name"): a for a in release.get("assets", []) if isinstance(a, dict)}
    sums_url = None
    if "SHA256SUMS" in assets:
        sums_url = assets["SHA256SUMS"].get("browser_download_url")
    new_block = render_sources(version, assets, sums_url)

    manifest_path = pathlib.Path(args.manifest)
    manifest = manifest_path.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(manifest):
        raise SystemExit(f"resolve-release: managed block not found in {manifest_path}")
    updated_manifest = pattern.sub(lambda _m: new_block, manifest, count=1)

    version_path = pathlib.Path(args.version_file)
    current = version_path.read_text(encoding="utf-8").strip() if version_path.exists() else ""
    set_output("version", version)
    if version == current and updated_manifest == manifest and not args.force:
        set_output("changed", "false")
        print(f"Concat {version} is already pinned; nothing to do.")
        return 0

    manifest_path.write_text(updated_manifest, encoding="utf-8")
    version_path.write_text(version + "\n", encoding="utf-8")

    metainfo_path = pathlib.Path(args.metainfo)
    if metainfo_path.exists() and version != current:
        metainfo = metainfo_path.read_text(encoding="utf-8")
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
        release_line = f'    <release version="{version}" date="{today}"/>'
        updated_meta = re.sub(
            r'\s*<release version="[^"]*" date="[^"]*"/>',
            "\n" + release_line,
            metainfo,
            count=1,
        )
        if updated_meta != metainfo:
            metainfo_path.write_text(updated_meta, encoding="utf-8")

    set_output("changed", "true")
    print(f"Pinned Concat {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
