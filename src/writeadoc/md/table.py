"""The table plugin of mistune, with the table wrapped in a scrollable container."""

import typing as t

from mistune.plugins.table import table as mistune_table


if t.TYPE_CHECKING:
    from mistune.core import BaseRenderer
    from mistune.markdown import Markdown


__all__ = ["table"]


def render_table(renderer: "BaseRenderer", text: str) -> str:
    return f'<div class="table-container"><table>\n{text}</table></div>\n'


def table(md: "Markdown") -> None:
    mistune_table(md)
    if md.renderer and md.renderer.NAME == "html":
        md.renderer.register("table", render_table)
