import re
import typing as t
from collections.abc import Callable

import mistune
from pygments import highlight
from pygments.formatters.html import HtmlFormatter
from pygments.lexers import get_lexer_by_name


class CustomHtmlFormatter(HtmlFormatter):
    """Adds ability to output line numbers in a new way."""

    # Capture `<span class="lineno">   1 </span>`
    RE_SPAN_NUMS = re.compile(
        r'(<span[^>]*?)(class="[^"]*\blinenos?\b[^"]*)"([^>]*)>([^<]+)(</span>)'
    )
    def _format_custom_line(self, m):
        """Format the custom line number."""
        return f'{m.group(1)}data-linenos="{m.group(4)}">{m.group(5)}'

    def _wrap_customlinenums(self, inner):
        """
        Wrapper to handle block inline line numbers.

        Don't display line numbers via `<span>  1</span>`,
        but include as `<span data-linenos="  1"></span>` and use CSS to display them:
        `[data-linenos]:before {content: attr(data-linenos);}`.
        This allows us to use inline and copy and paste without issue.
        """

        for tk, line in inner:
            if tk:
                line = self.RE_SPAN_NUMS.sub(self._format_custom_line, line)
            yield tk, line

    def wrap(self, source):
        """Wrap the source code."""
        if self.linenos == 2:  # "inline"
            source = self._wrap_customlinenums(source)
        return super().wrap(source)


def block_code(
    code: str, info: str | None, *, escape: Callable[[str], str] = mistune.escape
) -> str:
    code = code.strip()
    info = (info or "").strip()

    if not info:
        return f"<pre><code>{escape(code)}</code></pre>\n"

    lang, *attrs = info.split(maxsplit=1)
    options = parse_attrs(attrs[0].strip() if attrs else "")
    options["cssclass"] = f"highlight lang-{lang}"
    options["wrapcode"] = True

    try:
        lexer = get_lexer_by_name(lang, stripall=True)
        formatter = CustomHtmlFormatter(**options)
        result = highlight(code, lexer, formatter)
        return result.replace("<pre><span></span><code>", "<pre><code>")

    except Exception:
        return f'<div class="lang-{lang}"><pre><code>{escape(code)}</code></pre></div>\n'


def parse_attrs(attrs_str: str) -> dict[str, t.Any]:
    """Parse the attributes of a code block into options for the formatter.

    `title` is the file name to show, `linenums="start step"` turns on the
    line numbers, and `hl_lines="1 3-5"` highlights lines.
    """
    # Surrounding braces are optional
    attrs_str = attrs_str.lstrip("{").rstrip("}").strip()
    attrs: dict[str, t.Any] = dict(re.findall(r'(\w+)="([^"]*)"', attrs_str))

    if "title" in attrs:
        attrs["filename"] = attrs["title"]

    if "linenums" in attrs:
        attrs["linenos"] = "inline"
        start, *step = attrs["linenums"].split()
        if start.isdigit():
            attrs["linenostart"] = int(start)
        if step and step[0].isdigit():
            attrs["linenostep"] = int(step[0])

    if "hl_lines" in attrs:
        hl_lines = []
        for val in attrs["hl_lines"].split():
            if "-" in val:
                start, end = val.split("-", 1)
                if start.isdigit() and end.isdigit():
                    hl_lines.extend(range(int(start), int(end) + 1))
            elif val.isdigit():
                hl_lines.append(int(val))
        attrs["hl_lines"] = hl_lines

    return attrs
