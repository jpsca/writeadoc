import typing as t
from collections.abc import Callable, MutableMapping
from textwrap import dedent

import mistune
from mistune.directives import FencedDirective, TableOfContents
from mistune.plugins.abbr import abbr
from mistune.plugins.def_list import def_list
from mistune.plugins.footnotes import footnotes
from mistune.plugins.task_lists import task_lists

from .attrs import block_attrs, inline_attrs
from .formatting import insert, mark, strikethrough, subscript, superscript
from .html_renderer import HTMLRenderer
from .mdjx import mdjx
from .table import table
from .toc import add_toc_hook


renderer = HTMLRenderer(escape=False)

md = mistune.Markdown(
    renderer,
    plugins=[
        abbr,
        def_list,
        footnotes,
        task_lists,
        mdjx,
        block_attrs,
        inline_attrs,
        insert,
        mark,
        strikethrough,
        subscript,
        superscript,
        table,
        FencedDirective([
            TableOfContents(),
        ]),
    ]
)

add_toc_hook(md)


def render_markdown(source: str, **kwargs: t.Any) -> tuple[str, MutableMapping]:
    """Render the given Markdown source to HTML using the mistune renderer."""
    state = mistune.BlockState()
    state.env.update(kwargs)
    html, state = md.parse(source, state=state)
    return str(html), state.env


def render_inline_markdown(source: str) -> str:
    """Render the given Markdown source as inline content: without a `<p>`
    around it, and with no blocks (headings, lists, code blocks, etc.)."""
    state = mistune.BlockState()
    tokens = md.inline(source.strip(), state.env)
    return str(renderer(tokens, state))


def markdown_tag(*, caller: Callable[[], str], template: t.Any, inline: bool = False) -> str:
    """The `{% markdown %}` tag of the views: renders its body as markdown.

    With `{% markdown inline=True %}` the body is rendered as inline content,
    for the places where a paragraph is not allowed, like a `<label>`.
    """
    if inline:
        return render_inline_markdown(caller())
    html, _ = render_markdown(dedent(caller().strip("\n")))
    return html
