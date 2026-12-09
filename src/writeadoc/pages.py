"""Turning the `pages` given to `Docs` into the navigation and the list of pages."""

import typing as t
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import uuid4

from markupsafe import Markup

from .components import render_components
from .frontmatter import extract_metadata
from .md import render_markdown
from .search import extract_search_data
from .types import NavItem, PageData, PageRef, TMetadata
from .utils import logger


if t.TYPE_CHECKING:
    from .main import Docs


@dataclass(frozen=True)
class Section:
    """The section of the navigation a page is being added to."""

    title: str = ""
    url: str = ""
    # IDs of the navigation items containing the section, and its own
    parents: tuple[str, ...] = ()


class PagesProcessor:
    docs: "Docs"
    pages: list[PageData]

    def __init__(self, docs: "Docs"):
        self.docs = docs
        self.pages = []

    def run(
        self, user_pages: Sequence[str | dict[str, t.Any]]
    ) -> tuple[list[NavItem], list[PageData]]:
        """Process the pages structure into a navigation tree and a flat list of pages.

        An entry is either the path of a markdown file or a section: a dict with
        a `title`, its own `pages` and, optionally, an `icon`, an `id`, whether
        it starts `closed`, and the `path` of a page for the section itself.

        ```python
        pages = [
            "intro.md",
            {
                "title": "Getting Started",
                "icon": "icons/rocket.svg",
                "pages": [
                    "start/installation.md",
                    {
                        "path": "start/migrating.md",
                        "pages": ["start/migrating/themes.md"],
                    },
                ],
            },
        ]
        ```

        The navigation mirrors that structure, with a `NavItem` for each entry.
        The list has every page in reading order, starting with the home page:

        ```python
        [
            <Page />,
            <Page /docs/intro/>,
            <Page /docs/start/installation/>,
            <Page /docs/start/migrating/>,
            <Page /docs/start/migrating/themes/>,
        ]
        ```

        """
        self.pages = []

        index_page = self.process_index_page()
        if index_page:
            self.pages.append(index_page)

        nav = self.process_items(user_pages, Section())
        self.set_prev_next()
        for page in self.pages:
            page.search_data = extract_search_data(page)
        return nav, self.pages

    def process_index_page(self) -> PageData | None:
        if self.docs.skip_home:
            return None

        if not self.docs.catalog.has_component("theme/index.jx"):
            logger.warning("No index.jx view found.")
            return None

        url = self.docs.build_target.base_url
        defaults = {"id": "index", "title": self.docs.site.name}

        md_index = self.docs.content_dir / "index.md"
        if md_index.exists():
            return self.build_page(
                md_index,
                url=url,
                component="pages/index.jx",
                defaults={**defaults, "view": "theme/index.jx"},
            )

        # Just render the view
        return PageData(url=url, meta=defaults, component="theme/index.jx")

    def process_items(
        self,
        user_pages: Sequence[str | dict[str, t.Any]],
        section: Section,
    ) -> list[NavItem]:
        items = []
        for user_page in user_pages:
            if isinstance(user_page, str):
                items.append(self.process_page(user_page, section))
            elif isinstance(user_page, dict):
                items.append(self.process_section(user_page, section))
            else:
                raise ValueError(f"Invalid page entry: {user_page}")
        return items

    def process_section(self, user_page: dict[str, t.Any], parent: Section) -> NavItem:
        user_pages = user_page.get("pages", [])
        if not isinstance(user_pages, list) or not user_pages:
            raise ValueError(f"Section entry has invalid or empty 'pages': {user_page}")

        title = user_page.get("title")
        icon = user_page.get("icon") or ""
        url = ""
        id = user_page.get("id") or f"s-{uuid4().hex}"
        parents = (*parent.parents, id)

        sec_path = user_page.get("path")
        if sec_path:
            item = self.process_page(sec_path, replace(parent, parents=parents))
            title = title or item.title
            icon = icon or item.icon
            url = item.url

        if not title:
            raise ValueError(f"Section entry is missing 'title': {user_page}")

        return NavItem(
            title=title,
            id=id,
            url=url,
            icon=icon,
            pages=self.process_items(user_pages, Section(title, url, parents)),
            closed=bool(user_page.get("closed", False)),
        )

    def process_page(self, filename: str, section: Section) -> NavItem:
        relpath = Path(filename).with_suffix("").as_posix().strip("/")
        page = self.build_page(
            self.docs.content_dir / filename,
            url=f"{self.docs.build_target.base_url}docs/{relpath}/",
            component=f"pages/{relpath}.jx",
            section=section,
        )
        self.pages.append(page)
        return NavItem(title=page.title, id=page.id, url=page.url, icon=page.icon)

    def build_page(
        self,
        filepath: Path,
        *,
        url: str,
        component: str,
        section: Section | None = None,
        defaults: TMetadata | None = None,
    ) -> PageData:
        """Turn a markdown file into a page, and into the component that renders it."""
        section = section or Section()
        source, meta = self.read_file(filepath)
        for key, value in (defaults or {}).items():
            meta.setdefault(key, value)

        try:
            html, state = render_markdown(source, meta=meta, __file__=str(filepath))
        except Exception as err:
            raise RuntimeError(f"Error processing {filepath}") from err

        outpath = self.docs.pages_dir / component
        outpath.parent.mkdir(parents=True, exist_ok=True)
        # The global imports are added to a copy: the metadata of the page is
        # written to its `.md` and to `llms.txt`, and it must stay as authored.
        imports = {**self.docs.global_imports, **meta.get("imports", {})}
        component_source = render_components(html, {**meta, "imports": imports})
        outpath.write_text(component_source, encoding="utf-8")

        return PageData(
            url=url,
            section_title=section.title,
            section_url=section.url,
            meta=meta,
            source=source,
            content=Markup(html),
            filepath=filepath,
            component=component,
            toc=state.get("toc_items", []),
            parents=section.parents,
        )

    def read_file(self, filepath: Path) -> tuple[str, TMetadata]:
        if not filepath.exists():
            raise FileNotFoundError(f"File {filepath} does not exist.")

        logger.debug("Processing page: %s", filepath.relative_to(self.docs.content_dir))
        return extract_metadata(filepath.read_text(encoding="utf-8"))

    def set_prev_next(self) -> None:
        """Link each page to the previous and the next one, in reading order."""
        refs = [PageRef.from_page(page) for page in self.pages]
        for i, page in enumerate(self.pages):
            page.prev = refs[i - 1] if i > 0 else None
            page.next = refs[i + 1] if i + 1 < len(refs) else None
