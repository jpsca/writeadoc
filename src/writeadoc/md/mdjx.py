"""Plugin to parse the tags that start with an uppercase letter, like <Card>,
<Test> or <Header>, as components: blocks to be rendered by Jx later (if
imports are set up).

A component that appears on its own (at the start of a line, and with nothing
after its closing tag) is a block. Its tags are kept as they are, and its body
is parsed as markdown, like the rest of the page. So what Jx gets is the final
HTML of the body, and the component only has to print its `content`.

The headings of the body are part of the page, so they are listed in its
table of contents. A component with the `no-toc` attribute (`<Card no-toc>`)
keeps its headings, and those of the components inside it, out of the table.

A component like `<Autodoc />` renders headings of its own, in its view, where
the table of contents cannot see them. Those are declared in
`COMPONENT_HEADINGS`, and stored in the token for `toc.iter_headings`.

Rendering the body here, and not in the component, is what makes code safe:
a tag written inside a code block or a code span is escaped before Jx sees it,
so it is never taken for a component.
"""
import ast
import re
import typing as t
from textwrap import dedent

from mistune import BlockParser, BlockState, InlineParser, InlineState
from mistune.markdown import Markdown

from ..autodoc import autodoc_headings


if t.TYPE_CHECKING:
    from mistune.core import BaseRenderer


# Attribute pattern: properly handles > characters inside quoted attribute
# values, or inside an expression, by matching:
# - \{\{[\s\S]*?\}\} - a Jinja expression, like `{{ 2 > 1 }}`
# - [^>"'] - any char except >, ", or '
# - "[^"]*" - double-quoted strings
# - '[^']*' - single-quoted strings
# The groups are atomic, so a tag that never closes fails without trying
# every way of splitting its expressions.
ATTR = r"(?>(?>\{\{[\s\S]*?\}\})|[^>\"']|\"[^\"]*\"|'[^']*')*+"

# A fenced code block, up to its closing fence or to the end of the text
RE_FENCE = (
    r"^[ \t]*(?P<fence>`{3,}|~{3,})[^\n]*\n"
    r"[\s\S]*?"
    r"(?:^[ \t]*(?P=fence)[`~]*[ \t]*$|\Z)"
)
# An inline code span, in a single line
RE_CODE_SPAN = r"(?<!`)(?P<ticks>`+)(?!`)[^\n]*?(?<!`)(?P=ticks)(?!`)"

# A `{% fill name %}` or `{% endfill %}` tag of Jx, alone in its line
RE_FILL_TAG = r"^[ ]{0,3}\{%-?\s*(?:fill\s+[0-9A-Za-z_.:$-]+|endfill)\s*-?%\}[ \t]*$"

RX_BLANK = re.compile(r"[ \t]*$", re.MULTILINE)

# The `no-toc` attribute of a component, or a quoted value to be skipped
RX_NO_TOC = re.compile(r"""("[^"]*"|'[^']*')|\s+no-toc(?=[\s/>])""")


def parse_mdjx(block: BlockParser, m: re.Match[str], state: BlockState) -> int | None:
    """Parse a component: its tags are kept, and its body is parsed as markdown."""
    src = state.src
    tag = m.group("mdjx_tag")
    opening = m.group(0)
    end = m.end()
    closing = ""
    body = ""

    if not opening.rstrip().endswith("/>"):
        close_start = find_closing_tag(src, tag, end)
        if close_start == -1:
            return None
        body = src[end:close_start]
        closing = f"</{tag}>"
        end = close_start + len(closing)

    # Like any block of HTML, it must end its line
    blank = RX_BLANK.match(src, end)
    if not blank:
        return None

    opening, no_toc = pop_no_toc(opening)
    get_headings = COMPONENT_HEADINGS.get(tag)
    state.append_token({
        "type": "mdjx",
        "children": parse_body(block, body, state),
        "attrs": {"opening": opening, "closing": closing},
        "no_toc": no_toc,
        "headings": get_headings(parse_tag_attrs(opening, tag)) if get_headings else [],
    })
    return blank.end() + 1  # Position after trailing newline


# An attribute of a tag: a name, and maybe a value that is quoted, a Jinja
# expression, or a bare word.
RX_TAG_ATTR = re.compile(
    r"""(?P<name>[^\s"'<>/=]+)"""
    r"""(?:\s*=\s*(?:"(?P<dq>[^"]*)"|'(?P<sq>[^']*)'|\{\{(?P<expr>.*?)\}\}|(?P<bare>[^\s"'>]+)))?""",
    re.DOTALL,
)

# The components that render headers of their own, in their view. Each one has
# a function that takes the attributes of the component and returns the level,
# id and text of those headers, to be listed in the table of contents.
COMPONENT_HEADINGS: dict[str, t.Callable[[dict[str, t.Any]], list[tuple[int, str, str]]]] = {
    "Autodoc": autodoc_headings,
}


def parse_tag_attrs(opening: str, tag: str) -> dict[str, t.Any]:
    """Read the attributes of the opening tag of a component.

    An attribute without a value is `True`. A Jinja expression is only
    understood if it is a literal, like `{{ 3 }}`; otherwise the attribute
    is left out.
    """
    attrs: dict[str, t.Any] = {}
    source = opening.strip()[len(tag) + 1:].rstrip(">").rstrip("/")
    for match in RX_TAG_ATTR.finditer(source):
        name = match.group("name")
        if match.group("expr") is not None:
            try:
                attrs[name] = ast.literal_eval(match.group("expr").strip())
            except (ValueError, SyntaxError):
                pass
            continue
        for group in ("dq", "sq", "bare"):
            if match.group(group) is not None:
                attrs[name] = match.group(group)
                break
        else:
            attrs[name] = True
    return attrs


def pop_no_toc(opening: str) -> tuple[str, bool]:
    """Take the `no-toc` attribute out of the opening tag of a component.

    It is an option for the table of contents (see `toc.iter_headings`), not
    for the component, so Jx must not get it.

    Returns:
        The opening tag without the attribute, and whether it was there.

    """
    found = False

    def remove(match: re.Match[str]) -> str:
        nonlocal found
        if match.group(1):
            return match.group(0)
        found = True
        return ""

    return RX_NO_TOC.sub(remove, opening), found


def find_closing_tag(src: str, tag: str, pos: int) -> int:
    """Locate the closing tag of a component, honoring nesting and code.

    A tag inside a fenced code block or a code span is text, so it is skipped.

    Arguments:
        src: The markdown source.
        tag: The name of the component.
        pos: The offset just past the opening tag.

    Returns:
        The offset of the closing tag, or -1 if the component is never closed.

    """
    rx = re.compile(
        rf"(?P<code>{RE_FENCE}|{RE_CODE_SPAN})"
        rf"|(?P<open><{tag}(?=[\s/>]){ATTR}>)"
        rf"|(?P<close></{tag}>)",
        re.MULTILINE,
    )
    depth = 1

    while match := rx.search(src, pos):
        pos = match.end()
        if match.group("open"):
            if not match.group(0).rstrip().endswith("/>"):
                depth += 1
        elif match.group("close"):
            depth -= 1
            if depth == 0:
                return match.start()

    return -1


def parse_body(block: BlockParser, body: str, state: BlockState) -> list[dict[str, t.Any]]:
    """Parse the body of a component as markdown."""
    body = dedent(body.strip("\n"))
    if not body.strip():
        return []

    rules = block.rules
    if state.depth() >= block.max_nested_level - 1:
        rules = [rule for rule in rules if rule != "mdjx"]

    child = state.child_state(body)
    block.parse(child, rules)
    return child.tokens


def render_mdjx(renderer: "BaseRenderer", text: str, opening: str, closing: str) -> str:
    if not closing:
        return f"{opening}\n"
    return f"{opening}\n{text}{closing}\n"


def parse_fill_tag(block: BlockParser, m: re.Match[str], state: BlockState) -> int:
    """Keep a `{% fill %}` tag as it is, out of any paragraph."""
    state.append_token({"type": "mdjx_fill", "raw": m.group(0).strip()})
    return m.end() + 1


def render_fill_tag(renderer: "BaseRenderer", raw: str) -> str:
    return f"{raw}\n"


def parse_inline_mdjx(inline: InlineParser, m: re.Match[str], state: InlineState) -> int:
    """Keep the opening tag of a component used in the middle of a paragraph.

    Mistune already takes it for inline HTML, unless one of its attributes
    is an expression: its braces, spaces and quotes are not what it expects
    in a value, and `inline_attrs` would take them for attributes.
    """
    state.append_token({"type": "inline_html", "raw": m.group(0)})
    return m.end()


def mdjx(md: Markdown) -> None:
    """Register the rules to parse the components.

    The main one matches HTML tags that start with an uppercase letter
    (e.g., <Card>, <Test>) when they appear as block-level elements
    (at the start of a line, with optional leading spaces).

    The content inside these tags is parsed as markdown.
    """
    # Only the opening tag is matched here, be it of a self-closing tag
    # (<Tag />) or of a pair (<Tag>...</Tag>). `parse_mdjx` looks for the end
    # of the block, because a regular expression cannot tell a closing tag
    # from one written inside a code block, or that belongs to a nested
    # component with the same name.
    pattern = rf"^[ ]{{0,3}}<(?P<mdjx_tag>[A-Z][a-zA-Z0-9]*)(?=[\s/>]){ATTR}>"
    md.block.register("mdjx", pattern, parse_mdjx, before="raw_html")
    md.block.register("mdjx_fill", RE_FILL_TAG, parse_fill_tag, before="raw_html")
    # In the middle of a paragraph, only the opening tag needs a rule. The
    # closing one is inline HTML for mistune.
    inline_pattern = rf"<[A-Z][a-zA-Z0-9]*(?=\s){ATTR}>"
    md.inline.register("mdjx_inline", inline_pattern, parse_inline_mdjx, before="inline_html")
    if md.renderer and md.renderer.NAME == "html":
        md.renderer.register("mdjx", render_mdjx)
        md.renderer.register("mdjx_fill", render_fill_tag)
