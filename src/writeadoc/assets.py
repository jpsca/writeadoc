"""Publishing the `assets` folder into the build."""

import re
import shutil
from pathlib import Path


__all__ = ("symlink_assets", "copy_assets", "fingerprint_assets")


def symlink_assets(assets_dir: Path, target: Path) -> None:
    """Link the assets into the build, so edits show up without a rebuild."""
    if not assets_dir.exists():
        return
    if target.is_symlink():
        target.unlink()
    elif target.exists():
        shutil.rmtree(target)
    target.symlink_to(assets_dir)


def copy_assets(assets_dir: Path, target: Path) -> None:
    if not assets_dir.exists():
        return
    shutil.copytree(assets_dir, target, dirs_exist_ok=True)


def fingerprint_assets(out_dir: Path, *, prefix: str = "") -> None:
    """Add a `?v=…` to the asset URLs of the HTML files, for cache busting.

    The fingerprint of an asset is its modification time. Both the prefixed and
    the unprefixed URL of an asset are rewritten.
    """
    assets_path = out_dir / "assets"
    if not assets_path.exists():
        return

    fingerprints = {}
    for asset_file in assets_path.rglob("*.*"):
        if asset_file.is_file():
            name = asset_file.relative_to(assets_path).as_posix()
            fingerprints[name] = f"{name}?v={int(asset_file.stat().st_mtime):x}"
            print(f"Fingerprinting {name} -> {fingerprints[name]}")

    optional_prefix = f"(?:/{re.escape(prefix)})?" if prefix else ""
    rx_asset = re.compile(rf'((?:href|src)="{optional_prefix}/assets/)([^"]+)"')

    def add_fingerprint(match: re.Match[str]) -> str:
        name = match.group(2)
        return f'{match.group(1)}{fingerprints.get(name, name)}"'

    for html_file in out_dir.rglob("*.html"):
        content = html_file.read_text(encoding="utf-8")
        html_file.write_text(rx_asset.sub(add_fingerprint, content), encoding="utf-8")
