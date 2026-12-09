import re
import typing as t

from mistune import BlockState, InlineState
from mistune.markdown import Markdown


RE_ATTRS = r"\{\s*([^\}]+)\s*\}"

# Text between double braces, like `{{ name }}`. It is not a list of
# attributes, even if what is inside the outer braces looks like one.
RE_DOUBLE_BRACES = r"\{\{[\s\S]*?\}\}+"


def _handle_double_quote(s, tk):
    k, v = tk.split("=", 1)
    return k, v.strip('"')


def _handle_single_quote(s, tk):
    k, v = tk.split("=", 1)
    return k, v.strip("'")


def _handle_key_value(s, tk):
    return tk.split("=", 1)


def _handle_word(s, tk):
    if tk.startswith("."):
        return ".", tk[1:]
    if tk.startswith("#"):
        return "id", tk[1:]
    return tk, True


_scanner = re.Scanner(  # type: ignore
    [
        (r'[^ =}]+=".*?"', _handle_double_quote),
        (r"[^ =}]+='.*?'", _handle_single_quote),
        (r"[^ =}]+=[^ =}]+", _handle_key_value),
        (r"[^ =}]+", _handle_word),
        (r" ", None),
    ]
)


def parse_attrs(attrs_str: str) -> dict[str, t.Any]:
    """Parse an attribute list like `{ #id .class key="value" flag }`.

    The classes given with the `.class` shortcut are added after the ones
    of a `class` attribute.
    """
    attrs_str = attrs_str.strip("{}").strip()
    pairs, _ = _scanner.scan(attrs_str)

    attrs: dict[str, t.Any] = {}
    classes: list[str] = []
    for key, value in pairs:
        if key != ".":
            attrs[key] = value
        elif value not in classes:
            classes.append(value)

    if classes:
        attrs["class"] = " ".join(filter(None, [attrs.get("class"), *classes]))

    return attrs


def attach_attrs(group: str) -> t.Callable[..., int]:
    """Make a parser rule that adds the attributes to the previous token."""

    def attach(parser: t.Any, m: re.Match[str], state: BlockState | InlineState) -> int:
        attrs_str = m.groupdict().get(group)
        if attrs_str and state.tokens:
            state.tokens[-1].setdefault("attrs", {}).update(parse_attrs(attrs_str))
        return m.end()

    return attach


def parse_double_braces(parser: t.Any, m: re.Match[str], state: InlineState) -> int:
    """Keep the text between double braces as it is."""
    state.append_token({"type": "text", "raw": m.group(0)})
    return m.end()


def inline_attrs(md: Markdown) -> None:
    # Both rules can match at the same brace, so this one must go first
    md.inline.register(
        "double_braces",
        RE_DOUBLE_BRACES,
        parse_double_braces,
        before="link",
    )
    md.inline.register(
        "inline_attrs",
        RE_ATTRS,
        attach_attrs("inline_attrs"),
        before="link",  # Right before `link`, so after `double_braces`
    )


def block_attrs(md: Markdown) -> None:
    md.block.register(
        "block_attrs",
        rf"^\s*{RE_ATTRS}\s$",
        attach_attrs("block_attrs"),
    )
