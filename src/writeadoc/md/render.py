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


md = mistune.Markdown(
    HTMLRenderer(escape=False),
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


def markdown_tag(*, caller: Callable[[], str], template: t.Any) -> str:
    """The `{% markdown %}` tag of the views: renders its body as markdown."""
    html, _ = render_markdown(dedent(caller().strip("\n")))
    return html
