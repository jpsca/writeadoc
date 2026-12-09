import argparse
import datetime
import json
import signal
import sys
import typing as t
from collections.abc import Sequence
from functools import partial
from multiprocessing import Process
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

import jx
from jx.tools import check_all
from markupsafe import Markup

from .assets import copy_assets, fingerprint_assets, symlink_assets
from .autodoc import autodoc
from .devserver import start_observer, start_server
from .links import add_prefix_to_html, add_prefix_to_markdown, validate_links
from .md import markdown_tag
from .pages import PagesProcessor
from .types import Build, PageData, SiteData
from .utils import get_random_messages, logger, update_theme


# Rendered at the root of the main documentation, when the theme has a view
# for them (`theme/robots.txt.jx`, etc.)
EXTRA_FILES = ("not_found.html", "sitemap.xml", "robots.txt", "humans.txt")

BUILTIN_VIEWS = Path(__file__).parent / "views"


class Docs:
    pages: Sequence[str | dict[str, t.Any]]
    site: SiteData
    build_target: Build
    variants: "dict[str, Docs]"
    is_main: bool = True
    skip_home: bool
    importmap: dict[str, str]
    global_imports: dict[str, str]

    strings: dict[str, str]
    catalog: jx.Catalog
    pages_processor: PagesProcessor

    root_dir: Path
    content_dir: Path
    assets_dir: Path
    views_dir: Path
    archive_dir: Path
    pages_dir: Path
    compiled_dir: Path

    def __init__(
        self,
        root: str,
        /,
        *,
        pages: Sequence[str | dict[str, t.Any]],
        site: dict[str, t.Any] | None = None,
        prefix: str = "",
        variants: "dict[str, Docs] | None" = None,
        skip_home: bool = False,
        pages_dir: str | Path | None = None,
        compiled_dir: str | Path | None = None,
        importmap: dict[str, str] | None = None,
        global_imports: dict[str, str] | None = None,
        extra_folders: Sequence[str | Path] = (),
    ):
        """
        Initialize the Docs object.

        Arguments:
            root: The root folder of the documentation project.
            pages: The user-defined pages structure.
            site: The site metadata.
            prefix: The URL prefix for the documentation.
            variants: A dictionary of documentation variants.
            skip_home: Whether to skip generating the home page.
            pages_dir: Where to write the components generated from the markdown
                pages. A temporary folder by default.
            compiled_dir: Where to write the Python modules the views are
                compiled to. A temporary folder by default.
            importmap: Module specifiers for the import map, with the path
                (relative to the `assets` folder) or the URL of each one.
            extra_folders: Other folders of components to make available
                to the views and the pages.

        """
        root_dir = Path(root).resolve()
        if root_dir.is_file():
            root_dir = root_dir.parent
        if not root_dir.exists():
            raise FileNotFoundError(f"Path {root} does not exist.")
        self.root_dir = root_dir
        self.content_dir = root_dir / "content"
        self.assets_dir = root_dir / "assets"
        self.views_dir = root_dir / "views"
        self.archive_dir = root_dir / "archive"

        update_theme(self.views_dir)

        # The temporary folders are deleted when the process ends.
        self._tmp_dirs: list[TemporaryDirectory] = []
        self.pages_dir = self._work_dir(pages_dir, "wad-pages-")
        self.compiled_dir = self._work_dir(compiled_dir, "wad-py-")

        self.pages = pages
        self.site = SiteData(**(site or {}))
        self._base_url = self.site.base_url
        self.skip_home = skip_home
        self.importmap = importmap or {}
        self.global_imports = global_imports or {}
        self.strings = self._load_strings()

        self.variants = variants or {}
        for name, variant in self.variants.items():
            variant.content_dir = self.content_dir / name
            variant.is_main = False

        self.pages_processor = PagesProcessor(self)

        self.catalog = jx.Catalog(
            output=self.compiled_dir,
            site=self.site,
            tags={"markdown": markdown_tag},
            docs=self,
            _=self.translate,
            _now=datetime.datetime.now(tz=datetime.timezone.utc),
            _insert_asset=self.insert_asset,
            _render_importmap=self.render_importmap,
            _autodoc=autodoc
        )
        self.catalog.globals["catalog"] = self.catalog
        for folder in (
            *extra_folders,
            self.views_dir,
            self.pages_dir,
            BUILTIN_VIEWS
        ):
            self.catalog.add_folder(Path(folder))

        self._set_build_target(
            build_dir=root_dir / "build",
            prefix=prefix.strip("/").strip(),
        )
        self._check_views()

    def cli(self):
        parser = argparse.ArgumentParser(description="WriteADoc CLI")
        subparsers = parser.add_subparsers(dest="command")

        subparsers.add_parser("run", help="Run and watch for changes")

        build_parser = subparsers.add_parser(
            "build", help="Build the documentation for deployment"
        )
        build_parser.add_argument(
            "--archive",
            action="store_true",
            help="Build the current version as an archived documentation",
        )
        build_parser.add_argument(
            "--llm",
            action="store_true",
            help="Generate a `llms.txt` file with all the markdown content",
        )
        build_parser.add_argument(
            "--boring",
            action="store_true",
            help="Remove the random messages from the log output",
        )

        args = parser.parse_args()

        if args.command == "build":
            self.cli_build(archive=args.archive, llm=args.llm, boring=args.boring)
        else:
            self.cli_run()

    def cli_run(self) -> None:
        """Run the documentation server and watch for changes."""
        build_dir = Path(mkdtemp(prefix="wad-"))
        logger.debug("Build target directory: %s", build_dir)
        self._set_build_target(build_dir=build_dir, prefix=self.build_target.prefix)

        self.build(devmode=True)  # Initial build
        print()
        server = Process(target=start_server, args=(str(build_dir),), daemon=True)
        server.start()

        # Ctrl+C ends `start_observer` by itself. A SIGTERM must also get to
        # the `finally`, or the server would be left running.
        signal.signal(signal.SIGTERM, lambda *args: sys.exit(0))
        try:
            start_observer(self.root_dir, partial(self.build, devmode=True))
        finally:
            server.terminate()
            server.join()

    def cli_build(self, *, archive: bool, llm: bool = False, boring: bool = False) -> None:
        """Build the documentation for deployment."""
        prefix = self.build_target.prefix
        if archive:
            version = self.site.version
            self._set_build_target(
                build_dir=self.archive_dir,
                prefix=f"{prefix}/{version}" if prefix else version,
            )
            # The whole folder is the snapshot, variants included.
            for docs in (self, *self.variants.values()):
                docs.site.archived = True
        else:
            self._set_build_target(build_dir=self.root_dir / "build", prefix=prefix)

        self.build(devmode=False, llm=llm, boring=boring)
        print("\nDocumentation built successfully.")
        if archive:
            print(f"Archived documentation is available in the `archive/{self.site.version}` folder.")
        else:
            print("Documentation is available in the `build` folder.")

    def build(self, *, devmode: bool = True, llm: bool = False, boring: bool = False) -> None:
        self.catalog.compile()

        def cheer(message: str) -> None:
            if not boring:
                print(f"{message}...")

        messages = get_random_messages(3)
        cheer(messages[0])

        for variant in self.variants.values():
            variant.build(devmode=devmode, llm=llm, boring=boring)

        print("Processing pages...")
        self.site.nav, self.site.pages = self.pages_processor.run(self.pages)
        cheer(messages[1])

        print("Rendering pages...")
        for page in self.site.pages:
            self._render_page(page)
        cheer(messages[2])

        if llm:
            print("Building llms.txt...")
            self._render("theme/llm.jx", self.build_target.out_dir / "llms.txt")

        self._render_search_page()
        self._render_redirect_pages()
        add_prefix_to_html(
            self.build_target.out_dir,
            prefix=self.build_target.prefix,
            is_main=self.is_main,
        )
        self._validate_links()

        if self.is_main:
            self._render_extra()
            assets_target = self.build_target.out_dir / "assets"
            if devmode:
                symlink_assets(self.assets_dir, assets_target)
            else:
                print("Copying assets...")
                copy_assets(self.assets_dir, assets_target)
                print("Fingerprinting assets URLs...")
                fingerprint_assets(self.build_target.out_dir, prefix=self.build_target.prefix)

    def translate(self, key: str, **kwargs) -> str:
        """
        Translate a key using the strings dictionary.
        If the key does not exist, return the key itself.
        """
        string = self.strings.get(key, key)
        return string.format(**kwargs)

    def insert_asset(self, asset: str) -> str:
        """
        Read the asset and return the content
        """
        asset_path = self.assets_dir / asset
        if asset_path.exists():
            return Markup(asset_path.read_text(encoding="utf-8").strip())
        return ""

    def render_importmap(self) -> str:
        """Render a script tag containing the import map for the app's assets.

        An import map is a JSON object that maps module specifiers to URLs, allowing
        you to use bare module specifiers in your JavaScript code. For example, with
        the following import map:

        ```html
        <script type="importmap">
        {
            "imports": {
                "my-lib": "/static/my-lib.js"
            }
        }
        </script>
        ```

        You can import `my-lib` in your JavaScript code like this:

        ```js
        import { something } from "my-lib";
        ```

        The `render_importmap` function generates a script tag with the import map
        based on the docs configuration.

        """
        if not self.importmap:
            return ""
        imports = {
            name: path if path.startswith(("http", "/")) else f"/assets/{path}"
            for name, path in self.importmap.items()
        }
        json_imports = json.dumps({"imports": imports})
        return Markup(
            f'<script type="importmap" data-turbo-track="reload">{json_imports}</script>'
        )

    # Private

    def _work_dir(self, path: str | Path | None, prefix: str) -> Path:
        """The given folder, or a temporary one that lives as long as `self`."""
        if path is None:
            tmp_dir = TemporaryDirectory(prefix=prefix)
            self._tmp_dirs.append(tmp_dir)
            path = tmp_dir.name
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        logger.debug("Working directory: %s", path)
        return path

    def _load_strings(self) -> dict[str, str]:
        """The translations of the theme for the language of the site."""
        strings: dict[str, str] = {}
        # The strings of the project override the built-in ones, key by key
        for views_dir in (BUILTIN_VIEWS, self.views_dir):
            strings_file = views_dir / "theme" / "strings.json"
            if strings_file.exists():
                data = json.loads(strings_file.read_text(encoding="utf-8"))
                strings.update(data.get(self.site.lang, {}))
        return strings

    def _check_views(self) -> None:
        print("\nValidating views...")
        errors, _ = check_all(self.catalog)
        for error in errors:
            print(f"{error.file}:{error.line} - {error.message}")

    def _set_build_target(self, *, build_dir: Path, prefix: str) -> None:
        """Point this documentation, and its variants, at a build target.

        Variants are written into the same folder as their parent, under a prefix
        nested below the parent's. This is the only place that composes prefixes,
        so the build and the views stay in agreement.
        """
        variants = {}
        for name, variant in self.variants.items():
            variant._set_build_target(
                build_dir=build_dir,
                prefix=f"{prefix}/{name}" if prefix else name,
            )
            variants[name] = variant.build_target

        self.build_target = Build(dir=build_dir, prefix=prefix, variants=variants)
        self.catalog.globals["build"] = self.build_target

        base_url = self._base_url
        if prefix and not base_url.endswith(f"/{prefix}"):
            base_url = f"{base_url}/{prefix}"
        self.site.base_url = base_url

    def _write(self, outpath: Path, content: str) -> None:
        """Write a generated file, creating its parent folders."""
        outpath.parent.mkdir(parents=True, exist_ok=True)
        outpath.write_text(content, encoding="utf-8")
        logger.debug("Wrote %s", outpath)

    def _render(
        self,
        component: str,
        outpath: Path,
        *,
        page: PageData | None = None,
        **kwargs: t.Any,
    ) -> None:
        """Render a component into a file, with `page` available to its views."""
        try:
            html = self.catalog.render(
                component,
                globals={"page": page} if page else None,
                **kwargs,
            )
        except Exception as err:
            raise RuntimeError(f"Error rendering {component}") from err

        self._write(outpath, html)

    def _render_page(self, page: PageData) -> None:
        logger.debug("Rendering page: %s => %s", page.url, page.component)
        self._render(
            page.component or "",
            self.build_target.dir / page.url.strip("/") / "index.html",
            page=page,
        )
        self._write_source(page)

    def _write_source(self, page: PageData) -> None:
        """Write the markdown of a page beside it, as `<url>.md`.

        A page served at `/docs/models/` also gets a `/docs/models.md` holding
        its front matter and its markdown, so the source of any page can be read
        by appending `.md` to its URL. Pages rendered straight from a view, with
        no markdown behind them, are skipped.

        The markdown is the one the page was built from, so autodoc blocks appear
        expanded, matching what `llms.txt` contains.

        Under a prefix the links are rewritten to stay inside it, as
        `add_prefix_to_html` does for the HTML. An archived build is the
        exception: it keeps the source links, so its markdown stays the copy the
        version was written from.
        """
        if not page.source:
            return

        if page.url == self.build_target.base_url:
            outpath = self.build_target.out_dir / "index.md"
        else:
            outpath = self.build_target.dir / f"{page.url.strip('/')}.md"

        source = page.source
        if self.build_target.prefix and not self.site.archived:
            source = add_prefix_to_markdown(
                source,
                prefix=self.build_target.prefix,
                is_main=self.is_main,
            )

        self._write(outpath, f"{page.render_metadata(url=page.url)}\n\n{source}\n")

    def _render_search_page(self) -> None:
        if not self.catalog.has_component("theme/search.jx"):
            logger.warning("No search.jx view found.")
            return

        page = PageData(
            url=f"{self.build_target.base_url}search/",
            meta={"id": "search", "title": "Search"},
            component="theme/search.jx",
        )
        search_data = {}
        for p in self.site.pages:
            search_data.update(p.search_data or {})

        self._render(
            "theme/search.jx",
            self.build_target.out_dir / "search" / "index.html",
            page=page,
            search_data=search_data,
        )

    def _render_redirect_pages(self) -> None:
        if len(self.site.pages) < 2:
            # The "first" page is the next one after the index page, if any
            return

        # Use the first page as the redirect target
        url = self.site.pages[1].url
        html = (
            '<!DOCTYPE html><html><head><meta charset="utf-8">'
            f'<meta http-equiv="refresh" content="0; url={url}">'
            "<title></title></head><body></body></html>"
        )

        self._write(self.build_target.out_dir / "docs" / "index.html", html)

        if self.skip_home:
            self._write(self.build_target.out_dir / "index.html", html)

    def _render_extra(self) -> None:
        for file in EXTRA_FILES:
            component = f"theme/{file}.jx"
            if not self.catalog.has_component(component):
                logger.info("No view found for %s, skipping...", file)
                continue

            page = PageData(
                url=f"{self.build_target.base_url}{file}",
                meta={
                    "id": file.split(".")[0],
                    "title": file.replace("_", " ").title(),
                },
            )
            self._render(component, self.build_target.out_dir / file, page=page)

    def _validate_links(self) -> None:
        warnings = validate_links(
            self.site.pages,
            content_root=self.root_dir / "content",
            assets_dir=self.assets_dir,
            build_dir=self.build_target.dir,
            root_dir=self.root_dir,
            prefix=self.build_target.prefix,
            is_main=self.is_main,
        )
        if not warnings:
            return

        print("\n⚡ WARNING:")
        for warning in warnings:
            print(f"  {warning.filename}:{warning.lineno} - {warning.message}")
        print()
