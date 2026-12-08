"""The inline formatting plugins of mistune, rendering the attributes of a tag.

`~~strike~~{.cls}`, `==mark==`, `^^insert^^`, `^sup^`, and `~sub~` are parsed by
mistune. Only how they render changes: mistune's own renderers do not take the
attributes that `attrs.py` attaches to a token.
"""

import typing as t

from mistune.plugins import formatting

from .utils import render_attrs


if t.TYPE_CHECKING:
    from mistune.core import BaseRenderer
    from mistune.markdown import Markdown
    from mistune.plugins import Plugin


__all__ = ["strikethrough", "mark", "insert", "superscript", "subscript"]


def with_attrs(name: str, tag: str) -> "Plugin":
    """Make the mistune plugin `name` render as `tag`, attributes included."""
    mistune_plugin = getattr(formatting, name)

    def render(renderer: "BaseRenderer", text: str, **attrs: t.Any) -> str:
        return f"<{tag}{render_attrs(attrs)}>{text}</{tag}>"

    def plugin(md: "Markdown") -> None:
        mistune_plugin(md)
        if md.renderer and md.renderer.NAME == "html":
            md.renderer.register(name, render)

    return plugin


strikethrough = with_attrs("strikethrough", "del")
mark = with_attrs("mark", "mark")
insert = with_attrs("insert", "ins")
superscript = with_attrs("superscript", "sup")
subscript = with_attrs("subscript", "sub")
