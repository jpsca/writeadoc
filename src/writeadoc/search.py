import re
from html import escape
from html.parser import HTMLParser

from .types import PageData, TSearchData


def extract_search_data(page: PageData) -> TSearchData:
    """
    Extract search data from a single page.

    Arguments:
        page: The page to extract data from.

    Returns:
        SearchData object containing the search data.
    """
    parser = TextExtractor(page)
    html = prepare_html(page.content)
    if not html:
        return {}
    parser.feed(html)
    parser.close()
    return parser.docs


REMOVE_SELF_CLOSING_TAGS = (
    "hr",
    "input",
    "img",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
    "area",
    "base",
    "col",
    "command",
    "embed",
)

REMOVE_TAGS_AND_CONTENTS = (
    "button",
    "canvas",
    "dialog",
    "form",
    "iframe",
    "nav",
    "noscript",
    "script",
    "select",
    "style",
    "svg",
    "template",
    "textarea",
    "video",
)

REMOVE_TAGS_KEEP_CONTENT = (
    "a",
    "address",
    "article",
    "aside",
    "b",
    "code",
    "div",
    "em",
    "fieldset",
    "figure",
    "footer",
    "figcaption",
    "header",
    "i",
    "kbd",
    "main",
    "mark",
    "samp",
    "section",
    "span",
    "strong",
    "tfoot",
)

HTML_HEADER = ("h1", "h2", "h3", "h4", "h5", "h6")

HTML_PRE = "pre"

HTML_FRAGMENT_SEP = (*HTML_HEADER, "blockquote", "p", "pre", "table")

RX_MULTIPLE_SPACES = re.compile(r"\s+")

# Compiled once. `[^>]*` (not `.*?`) matches attributes without backtracking,
# and `\b` keeps short tag names from matching longer ones (e.g. `a` vs `article`).
RX_REMOVE_SELF_CLOSING = re.compile(
    rf"<(?:{'|'.join(REMOVE_SELF_CLOSING_TAGS)})\b[^>]*/?>",
    flags=re.IGNORECASE,
)
RX_REMOVE_TAGS_AND_CONTENTS = re.compile(
    rf"<({'|'.join(REMOVE_TAGS_AND_CONTENTS)})\b[^>]*>.*?</\1\s*>",
    flags=re.DOTALL | re.IGNORECASE,
)
# Unwrap tags by deleting the open/close markers separately. Pairing them with
# `<tag>(.*?)</tag>` backtracks catastrophically on deeply nested tags.
RX_REMOVE_TAGS_KEEP_CONTENT = re.compile(
    rf"</?(?:{'|'.join(REMOVE_TAGS_KEEP_CONTENT)})\b[^>]*>",
    flags=re.IGNORECASE,
)


def prepare_html(html: str) -> str:
    """
    Prepare HTML content by removing unwanted tags and contents.

    Arguments:
        html: The HTML content to prepare.

    Returns:
        Cleaned HTML content.
    """
    if not html:
        return ""

    html = RX_REMOVE_SELF_CLOSING.sub("", html)
    html = RX_REMOVE_TAGS_AND_CONTENTS.sub("", html)
    html = RX_REMOVE_TAGS_KEEP_CONTENT.sub("", html)
    return html.strip()


class TextExtractor(HTMLParser):
    """Split the text of a page into fragments, one per block of content.

    Each fragment is indexed under the heading it follows.
    """

    def __init__(self, page: PageData):
        super().__init__()
        self.docs: TSearchData = {}
        self._page = page
        self._tag = "p"
        self._in_header = False
        self._hash = ""
        self._title: list[str] = []
        self._content: list[str] = []
        self._id = 1

    def handle_starttag(self, tag: str, attrs: list):
        self._tag = tag

        if tag in HTML_FRAGMENT_SEP and self._content:
            self.save_fragment()

        if tag in HTML_HEADER:
            self._title = []
            self._in_header = True
            header_id = dict(attrs).get("id")
            if header_id is not None:
                self._hash = header_id

    def handle_endtag(self, tag: str):
        if tag in HTML_HEADER:
            self._in_header = False

    def handle_data(self, data: str):
        if self._tag == HTML_PRE:
            if data.strip():
                self._content.append(f"<pre>{escape(data, quote=False)}</pre>")
            return

        if self._in_header:
            data = data.replace("&para;", "").replace("¶", "")

        data = escape(data, quote=False).replace("\n", "")
        data = RX_MULTIPLE_SPACES.sub(" ", data)
        if not data:
            return

        if self._in_header:
            self._title.append(data)
        else:
            self._content.append(data)

    def save_fragment(self):
        title = "".join(self._title).strip()
        title = RX_MULTIPLE_SPACES.sub(" ", title)
        if not title:
            title = self._page.title

        content = "".join(self._content)
        if not content or content == self._page.title:
            return

        url = self._page.url
        if self._hash:
            url = f"{self._page.url}#{self._hash}"

        self.docs[f"{url}{self._id}"] = {
            "title": title,
            "content": content,
            "section": self._page.section_title,
            "url": url,
        }
        self._content = []
        self._id += 1

    def close(self):
        if self._content:
            self.save_fragment()
        super().close()
