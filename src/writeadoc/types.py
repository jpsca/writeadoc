import typing as t
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from .frontmatter import render_metadata


__all__ = (
    "TMetadata",
    "Build",
    "PageRef",
    "TSearchPageData",
    "TSearchData",
    "NavItem",
    "PageData",
    "SiteData",
)


TMetadata = dict[str, t.Any]


@dataclass(frozen=True)
class Build:
    """Where the documentation is being written, and under which URL prefix.

    Available to the views as `build`. A variant's prefix is nested below its
    parent's, and every variant is written into the same folder, so a view can
    reach them all through `build.variants`.

    Attributes:
        dir: The folder the generated files are written into.
        prefix: The URL prefix of this documentation, without slashes.
        variants: The build of each variant, by name.

    """

    dir: Path
    prefix: str = ""
    variants: "dict[str, Build]" = field(default_factory=dict)

    @property
    def out_dir(self) -> Path:
        """The folder this documentation's own files are written into."""
        return self.dir / self.prefix

    @property
    def base_url(self) -> str:
        """The root URL path this documentation is served from."""
        return f"/{self.prefix}/" if self.prefix else "/"


def slug_from_url(url: str) -> str:
    """Derive a readable identifier from a page URL."""
    return (
        url.strip()
        .replace("docs/", "")
        .replace("/", "-")
        .replace(" ", "-")
        .strip("-")
    )


class TSearchPageData(t.TypedDict):
    """
    SearchData represents the data structure for search functionality.
    It contains a mapping of page identifiers to their searchable content.
    """

    title: str
    content: str
    section: str
    url: str


TSearchData = dict[str, TSearchPageData]


@dataclass(kw_only=True, repr=False, eq=False)
class NavItem:
    """An entry of the navigation: a page, or a section with pages of its own."""

    id: str = ""
    title: str
    url: str = ""
    icon: str = ""
    pages: "list[NavItem]" = field(default_factory=list)
    # Whether the item is closed (collapsed)
    closed: bool = False

    def __post_init__(self) -> None:
        self.id = self.id or slug_from_url(self.url) or uuid4().hex

    def dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "url": self.url,
            "icon": self.icon,
            "pages": [p.dict() for p in self.pages],
        }

    def __repr__(self) -> str:
        return str(self.dict())


@dataclass
class PageRef:
    id: str
    title: str
    url: str
    section: str

    @classmethod
    def from_page(cls, page: "PageData") -> t.Self:
        return cls(
            id=page.id,
            title=page.title,
            url=page.url,
            section=page.section_title,
        )


class PageData:
    """A single page, available to its view as `page`.

    Attributes:
        url:
            The absolute URL path of the page, prefix included.
            The title of the section containing it, if any.
        section_url:
            The URL of that section, if it has a page of its own.
        meta:
            The front matter. An `id` is added if the page did not set one.
        source:
            The markdown source
        content:
            The rendered HTML.
        filepath:
            The markdown file, or `None` for a page rendered straight from
            a view, such as the search page.
        component:
            The component that renders the page.
        toc:
            The tree of headings found in the page.
        parents:
            The ids of the navigation items containing this page.
        prev:
            The previous page in reading order. Filled in by the build.
        next:
            The next page in reading order. Filled in by the build.
        search_data:
            What the search index holds for this page. Filled in by
            the build.

    """

    # A handwritten `__init__` instead of a dataclass, because its signature
    # is part of the published API documentation.
    def __init__(
        self,
        *,
        url: str = "",
        section_title: str = "",
        section_url: str = "",
        meta: TMetadata | None = None,
        source: str = "",
        content: str = "",
        filepath: Path | None = None,
        component: str | None = None,
        toc: list[t.Any] | None = None,
        parents: tuple[str, ...] = (),
    ):
        self.url = url
        self.section_title = section_title
        self.section_url = section_url
        self.meta = meta or {}
        self.meta.setdefault("id", slug_from_url(url) or uuid4().hex)
        self.source = source
        self.content = content
        self.filepath = filepath
        self.component = component
        self.toc = toc or []
        self.parents = parents
        self.prev: PageRef | None = None
        self.next: PageRef | None = None
        self.search_data: TSearchData | None = None

    @property
    def id(self) -> str:
        """The page id, defaulting to a slug built from its URL."""
        return self.meta["id"]

    @property
    def title(self) -> str:
        """The `title` from the front matter, defaulting to the file name."""
        return self.meta.get("title", self.filepath.name if self.filepath else "")

    @property
    def icon(self) -> str:
        """The `icon` from the front matter, for the navigation."""
        return self.meta.get("icon", "")

    def __repr__(self) -> str:
        return f"<Page {self.url}>"

    def render_metadata(self, **kwargs) -> str:
        """Render this page's metadata as a front matter block.

        Arguments:
            **kwargs: Extra entries to add to the metadata.

        Returns:
            The metadata between `---` delimiters, as `llms.txt` includes it.

        """
        return render_metadata(self.meta, **kwargs)


class SiteData:
    """The site-wide metadata, available to the views as `site`.

    Any other key given to `Docs(site={...})` becomes an attribute too, for the
    views to use. Reading one that was never set raises, so a typo in a view
    fails the build instead of quietly rendering nothing.

    Attributes:
        name: The name of the documentation.
        version: The version being documented.
        base_url: The absolute URL of the site, without a trailing slash.
        lang: The language code of this documentation.
        description: Used by the default theme for the meta description.
        source_code: Used by the default theme to link to the repository.
        archived: Whether this is an archived build of an older version.
        pages: Every page, in reading order. Filled in by the build.
        nav: The navigation tree. Filled in by the build.

    """

    name: str = "WriteADoc"
    version: str = "1.0"
    base_url: str = ""
    lang: str = "en"
    description: str = ""
    source_code: str = ""
    archived: bool = False
    pages: list[PageData]
    nav: list[NavItem]

    def __init__(self, **data: t.Any):
        for key, value in data.items():
            if key.startswith("_"):
                continue
            setattr(self, key, value)

        # Build state, not configuration: a value given for these is ignored.
        self.archived = False
        self.pages = []
        self.nav = []

        self.base_url = (self.base_url or "").rstrip("/")

