"""Turning the HTML produced from markdown into a Jx component.

This is the second half of a feature whose first half lives in `md/mdjx.py`.
That one is a mistune plugin: it keeps the tags that start with an uppercase
letter (`<Card>…</Card>`) as they are, and renders what is inside them as
markdown. This module wraps that HTML into the source of a component, which Jx
compiles and renders with the layout of the page around it.

Braces are what makes it awkward. Markdown output routinely contains literal
`{` and `}` that Jinja must not interpret, in code blocks or CSS snippets, so
every brace is wrapped in a `{% raw %}` block. There are two exceptions, both
real Jinja that has to survive the swap, so they are pulled out first and put
back once the braces are neutralized:

- The expressions used as the value of an attribute, in the opening tag of a
  component: `<Select items={{ [1, 2] }} />`.
- The `{% fill %}` tags written inside a component's body.
"""

import re

from .types import TMetadata


__all__ = ("render_components",)


BUILTIN_IMPORTS = {
    "Admonition": "_wad/admonition.jx",
    "Error": "_wad/error.jx",
    "New": "_wad/new.jx",
    "Note": "_wad/note.jx",
    "Tip": "_wad/tip.jx",
    "Warning": "_wad/warning.jx",
    "WIP": "_wad/wip.jx",
    "Autodoc": "_wad/autodoc.jx",
    "Figure": "_wad/figure.jx",
    "Tab": "_wad/tab.jx",
}

RX_FILL_TAG = re.compile(
    r"{%-?\s*(?:fill\s+[0-9A-Za-z_.:$-]+|endfill)\s*-?%}"
)

# Sentinels standing in for braces, and for a lifted expression or `{% fill %}` tag. They are
# control characters, so they cannot collide with anything in the page.
OPEN_REPL = "\u0002"
CLOSE_REPL = "\u0003"
FILL_OPEN = "\u0004"
FILL_CLOSE = "\u0005"


def render_components(html: str, meta: TMetadata) -> str:
    """Turn the HTML of a page into a Jx component, leaving literal braces alone.

    Arguments:
        html: The HTML produced from the markdown source.
        meta: The page metadata. Its `imports` are the components the page
            uses, and its `view` the layout that wraps it.

    Returns:
        The source of a Jx component that renders the page.

    """
    imports = meta.get("imports", {})
    if not isinstance(imports, dict):
        raise ValueError("Invalid 'imports' in metadata, must be a dict")

    # The layout view wraps the page. A copy, so it stays out of the metadata.
    imports = {
        **BUILTIN_IMPORTS,
        **imports,
        "PageLayout": meta.get("view", "theme/page.jx")
    }

    # The expressions go first, so the scanning of the tags that comes after
    # never sees them: they can have a `>` or a quote of their own.
    html, exprs = protect_attr_exprs(html, imports)
    html, fill_tags = protect_fill_tags(html, imports)

    html = html.replace("{", OPEN_REPL).replace("}", CLOSE_REPL)
    html = html.replace(OPEN_REPL, "{%raw%}{{%endraw%}").replace(CLOSE_REPL, "{%raw%}}{%endraw%}")
    for token, original in fill_tags + exprs:
        html = html.replace(token, original)

    jx_imports = "\n".join(
        f'{{# import "{path}" as {name} #}}' for name, path in imports.items()
    )
    return f"{jx_imports}\n<PageLayout>\n{html}\n</PageLayout>"


def protect_attr_exprs(
    source: str,
    imports: dict[str, str],
) -> tuple[str, list[tuple[str, str]]]:
    """Lift the expressions used as attribute values in the tags of components.

    Only an `attr={{ ... }}` in the opening tag of an imported component
    counts. An expression inside a quoted value, or anywhere else in the
    page, is still plain text.

    Returns the source with each of them replaced by a sentinel token, and the
    tokens paired with the expression they stand for.
    """
    if "{{" not in source:
        return source, []

    names = [re.escape(name) for name in imports]
    if not names:
        return source, []

    tag_rx = re.compile(rf"<(?:{'|'.join(names)})(?=\s|/|>)")
    exprs: list[tuple[str, str]] = []
    result = []
    pos = 0  # Where to look for the next tag
    done = 0  # Up to where the source is already in the result

    while match := tag_rx.search(source, pos):
        spans, tag_end = find_attr_exprs(source, match.end())
        # A tag that never closes is left alone, expressions included
        if tag_end == -1:
            pos = match.end()
            continue

        for start, end in spans:
            token = f"{FILL_OPEN}WAD_EXPR_{len(exprs)}{FILL_CLOSE}"
            exprs.append((token, source[start:end]))
            result.append(source[done:start])
            result.append(token)
            done = end
        pos = tag_end

    result.append(source[done:])
    return "".join(result), exprs


def find_attr_exprs(source: str, pos: int) -> tuple[list[tuple[int, int]], int]:
    """Scan an opening tag for the expressions used as attribute values.

    Arguments:
        source: The HTML of the page.
        pos: The offset just past the name of the tag.

    Returns:
        The start and end offsets of each `{{ ... }}`, and the offset just
        past the `>` closing the tag, or -1 if the tag is never closed.

    """
    spans: list[tuple[int, int]] = []
    i = pos
    size = len(source)

    while i < size:
        ch = source[i]
        if ch == ">":
            return spans, i + 1
        if ch in "\"'":
            i = source.find(ch, i + 1)
            if i == -1:
                break
        elif ch == "=" and (start := skip_spaces(source, i + 1)) and source.startswith("{{", start):
            end = find_expr_end(source, start + 2)
            if end == -1:
                break
            spans.append((start, end))
            i = end
            continue
        i += 1

    return [], -1


def skip_spaces(source: str, pos: int) -> int:
    """Offset of the first character that is not a space, from `pos` on."""
    while pos < len(source) and source[pos].isspace():
        pos += 1
    return pos


def find_expr_end(source: str, pos: int) -> int:
    """Offset just past the `}}` closing an expression.

    The `}}` that ends the expression is the first one that is not inside a
    string, nor closes a bracket opened in the expression, so a dict inside
    a dict (`{{ {"a": {"b": 1}} }}`) does not end it early.

    Arguments:
        source: The HTML of the page.
        pos: The offset just past the opening `{{`.

    Returns:
        The offset, or -1 if the expression is never closed.

    """
    depth = 0
    i = pos
    size = len(source)

    while i < size:
        ch = source[i]
        if ch in "\"'":
            i += 1
            while i < size and source[i] != ch:
                i += 2 if source[i] == "\\" else 1
        elif ch in "([{":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "}":
            if depth <= 0:
                return i + 2 if source.startswith("}}", i) else -1
            depth -= 1
        i += 1

    return -1


def protect_fill_tags(
    source: str,
    imports: dict[str, str],
) -> tuple[str, list[tuple[str, str]]]:
    """Lift the `{% fill %}` tags written inside a component's body.

    Returns the source with each of them replaced by a sentinel token, and the
    tokens paired with the tag they stand for.
    """
    if "{%" not in source:
        return source, []

    names = [re.escape(name) for name in imports]
    if not names:
        return source, []

    tag_rx = re.compile(rf"<(?P<tag>{'|'.join(names)})(?=\s|/|>)")
    fill_tags: list[tuple[str, str]] = []

    def protect_fill(match: re.Match[str]) -> str:
        token = f"{FILL_OPEN}WAD_FILL_{len(fill_tags)}{FILL_CLOSE}"
        fill_tags.append((token, match.group(0)))
        return token

    result = []
    pos = 0  # Where to look for the next tag
    done = 0  # Up to where the source is already in the result

    while match := tag_rx.search(source, pos):
        tag = match.group("tag")
        tag_end = find_tag_end(source, match.end())
        if tag_end == -1:
            pos = match.end()
            continue

        if source[match.start():tag_end].rstrip().endswith("/>"):
            pos = tag_end
            continue

        close_start, close_end = find_closing_tag(source, tag, tag_end)
        if close_start == -1:
            pos = tag_end
            continue

        # A tag that was skipped above (self-closing, or never closed) is
        # between `done` and here, and it is copied with the rest.
        result.append(source[done:tag_end])
        result.append(RX_FILL_TAG.sub(protect_fill, source[tag_end:close_start]))
        result.append(source[close_start:close_end])
        pos = done = close_end

    if not result:
        return source, fill_tags

    result.append(source[done:])
    return "".join(result), fill_tags


def find_closing_tag(source: str, tag: str, pos: int) -> tuple[int, int]:
    """Locate the closing tag matching an already open one, honoring nesting.

    Returns the start and end offsets of the closing tag, or `(-1, -1)` if the
    tag is never closed.
    """
    open_rx = re.compile(rf"<{re.escape(tag)}(?=\s|/|>)")
    close_tag = f"</{tag}>"
    close_len = len(close_tag)
    depth = 1

    while depth:
        next_open = open_rx.search(source, pos)
        next_close = source.find(close_tag, pos)

        if next_close == -1:
            return -1, -1

        if next_open and next_open.start() < next_close:
            tag_end = find_tag_end(source, next_open.end())
            if tag_end == -1:
                return -1, -1
            if not source[next_open.start():tag_end].rstrip().endswith("/>"):
                depth += 1
            pos = tag_end
            continue

        depth -= 1
        if depth == 0:
            return next_close, next_close + close_len
        pos = next_close + close_len

    return -1, -1


def find_tag_end(source: str, pos: int) -> int:
    """Offset just past the `>` closing an opening tag, ignoring quoted `>`.

    Returns -1 if the tag is never closed.
    """
    in_single_quotes = False
    in_double_quotes = False

    for i in range(pos, len(source)):
        ch = source[i]
        if ch == "'" and not in_double_quotes:
            in_single_quotes = not in_single_quotes
        elif ch == '"' and not in_single_quotes:
            in_double_quotes = not in_double_quotes
        elif ch == ">" and not in_single_quotes and not in_double_quotes:
            return i + 1

    return -1
