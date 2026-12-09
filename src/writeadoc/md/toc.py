import re
import typing as t
from collections import abc

from mistune.core import BlockState
from mistune.util import striptags


if t.TYPE_CHECKING:
    from mistune.markdown import Markdown


RX_ATTRS_IN_HEADER = re.compile(r"(?<!/)\{([^\n\r}]*)\}")


def slugify(value: str, separator: str = "-") -> str:
    """Slugify a string, to make it URL friendly."""
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    return re.sub(rf"[{separator}\s]+", separator, value)


def heading_id(token: dict[str, t.Any]) -> str:
    if "id" in token.get("attrs", {}):
        return token["attrs"]["id"]
    value = RX_ATTRS_IN_HEADER.sub("", token["text"]).strip()
    return slugify(value)


def add_toc_hook(
    md: "Markdown",
    min_level: int = 1,
    max_level: int = 3,
) -> None:
    """Add a hook to save toc items into `state.env`.

    Arguments:
        md:
            Markdown instance
        min_level:
            Minimum heading level
        max_level:
            Maximum heading level

    """

    def toc_hook(md: "Markdown", state: "BlockState") -> None:
        outline = []
        for tok, in_toc in iter_headings(state.tokens):
            in_levels = min_level <= tok["attrs"]["level"] <= max_level
            # Compute ids from the original (un-numbered) heading text so
            # anchors stay stable regardless of numbering.
            if in_levels and tok["type"] == "heading":
                tok["attrs"]["id"] = heading_id(tok)
            if in_toc:
                outline.append(tok)

        # Only the headings of the markdown are numbered: those rendered by a
        # component are not tokens, so their text cannot be changed here.
        if state.env.get("meta", {}).get("number_headers", False):
            number_headings(outline)

        toc_items = []
        for tok in outline:
            attrs = tok["attrs"]
            if not min_level <= attrs["level"] <= max_level:
                continue
            if tok["type"] == "heading":
                toc_items.append(normalize_toc_item(md, tok, parent=state))
            else:
                toc_items.append((attrs["level"], attrs["id"], tok["text"]))
        state.env["toc_items"] = toc_items

    md.before_render_hooks.append(toc_hook)


def iter_headings(
    tokens: list[dict[str, t.Any]],
    in_toc: bool = True,
) -> abc.Iterator[tuple[dict[str, t.Any], bool]]:
    """The heading tokens of a page, in order, and whether each one belongs to
    its outline: the headings that are numbered and listed in the toc.

    The body of a component is part of the page, so its headings are included,
    at any depth, and so are the ones a component renders in its view (see
    `mdjx.COMPONENT_HEADINGS`). They are left out of the outline if the component, or one
    that contains it, has the `no-toc` attribute. The headings inside other
    blocks, like a quote or a tab, are not returned.
    """
    for tok in tokens:
        if tok["type"] == "heading":
            yield tok, in_toc
        elif tok["type"] == "mdjx":
            in_component = in_toc and not tok.get("no_toc")
            # The headings the component renders by itself, in its view. They
            # are not tokens, so they are returned in the shape of one.
            for level, id_, text in tok.get("headings", ()):
                yield {
                    "type": "component_heading",
                    "attrs": {"level": level, "id": id_},
                    "text": text,
                }, in_component
            yield from iter_headings(tok["children"], in_toc=in_component)


def number_headings(tokens: list[dict[str, t.Any]]) -> None:
    """Prepend hierarchical numbering to heading tokens of level >= 2.

    Mutates each heading token's `text` in place. The numbering scheme is:

    - h2 -> `"1. "`, `"2. "`
    - h3 -> `"1.1 "`, `"1.2 "`
    - h4 -> `"1.1.1 "`
    - etc.
    """
    counters: list[int] = []
    for tok in tokens:
        if tok.get("type") != "heading":
            continue
        level = tok["attrs"]["level"]
        if level < 2:
            continue

        depth = level - 1  # h2 -> depth 1, h3 -> depth 2, ...
        if len(counters) < depth:
            counters.extend([0] * (depth - len(counters)))
        else:
            del counters[depth:]
        counters[depth - 1] += 1

        if depth == 1:
            prefix = f'<span class="num">{counters[0]}.</span> '
        else:
            prefix = f'<span class="num">{".".join(str(n) for n in counters)}</span> '
        tok["text"] = prefix + tok["text"]


def normalize_toc_item(
    md: "Markdown",
    token: dict[str, t.Any],
    parent: t.Any | None = None,
) -> tuple[int, str, str]:
    text = token["text"]
    tokens = md.inline(text, parent.env if parent else {})
    assert md.renderer is not None
    html = md.renderer(tokens, BlockState())
    text = striptags(html)
    attrs = token["attrs"]
    return attrs["level"], attrs["id"], text
