import pytest

from writeadoc.md import render_markdown
from writeadoc.md.mdjx import parse_tag_attrs


def test_inline_html():
    """The content inside should be processed as markdown."""
    source = (
        """The <span title="meh">_HTML_</span> specification\n"""
    )
    expected = """<p>The <span title="meh"><em>HTML</em></span> specification</p>\n"""
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert result == expected


def test_inline_tag():
    """The content inside should be processed as markdown."""
    source = (
        """The <Test title="meh">_HTML_</Test> specification\n"""
    )
    expected = """<p>The <Test title="meh"><em>HTML</em></Test> specification</p>\n"""
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert result == expected


def test_block_html():
    """The content inside should be treated as a raw block."""
    source = """lorem

<h2>Hello **World**</h2>

ipsum
"""
    expected = """<p>lorem</p>
<h2>Hello **World**</h2>

<p>ipsum</p>
"""
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert result == expected


# Components: the tags that start with an uppercase letter. As blocks, their
# tags are kept and their body is rendered as markdown.

COMPONENTS = [
    # The body is markdown
    (
        "lorem\n\n<Test>Hello **World**</Test>\n\nipsum\n",
        "<p>lorem</p>\n<Test>\n<p>Hello <strong>World</strong></p>\n</Test>\n<p>ipsum</p>\n",
    ),
    # The attributes are kept as they are
    (
        '<Card class="hi" title="a > b">This **is** a test</Card>\n',
        '<Card class="hi" title="a > b">\n<p>This <strong>is</strong> a test</p>\n</Card>\n',
    ),
    # Two blocks in consecutive lines
    (
        "<Lorem>Hello</Lorem>\n<Ipsum>World</Ipsum>\n",
        "<Lorem>\n<p>Hello</p>\n</Lorem>\n<Ipsum>\n<p>World</p>\n</Ipsum>\n",
    ),
    # Nested
    (
        "<Card>\n<Header>Hello World</Header>\n</Card>\n",
        "<Card>\n<Header>\n<p>Hello World</p>\n</Header>\n</Card>\n",
    ),
    # Nested and indented: the body is dedented, so it is not a code block
    (
        "<Card>\n    <Header>Hello World</Header>\n\n    Bye\n</Card>\n",
        "<Card>\n<Header>\n<p>Hello World</p>\n</Header>\n<p>Bye</p>\n</Card>\n",
    ),
    # Nested, with the same name
    (
        "<Card>\n<Card>Hello</Card>\n<Card />\n</Card>\n\nipsum\n",
        "<Card>\n<Card>\n<p>Hello</p>\n</Card>\n<Card />\n</Card>\n<p>ipsum</p>\n",
    ),
    # Self-closing
    (
        'lorem\n\n<Test class="test" />\n<Test class="test"/>\n\nipsum\n',
        '<p>lorem</p>\n<Test class="test" />\n<Test class="test"/>\n<p>ipsum</p>\n',
    ),
    # Empty
    ("<Card></Card>\n", "<Card>\n</Card>\n"),
    # Blocks of markdown in the body
    (
        "<Card>\n## Title\n\n> one\n\n----\n</Card>\n",
        '<Card>\n<h2 id="title">Title</h2>\n<blockquote><p>one</p>\n</blockquote>\n<hr/>\n</Card>\n',
    ),
    # The `fill` tags of Jx are not wrapped in a paragraph
    (
        "<Card>\n{% fill title %}\nHi\n{% endfill %}\n\nBody\n</Card>\n",
        "<Card>\n{% fill title %}\n<p>Hi</p>\n{% endfill %}\n<p>Body</p>\n</Card>\n",
    ),
]


@pytest.mark.parametrize("source, expected", COMPONENTS)
def test_component(source, expected):
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert result == expected


def test_component_tag_inside_fenced_code():
    """A tag inside a code block is text: it is escaped, and it does not close
    the component."""
    source = """<Figure class="columns">

```
<Figure>
![Alt text](/assets/images/image.png){ .left }
</Figure>
```

</Figure>

ipsum
"""
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert result.startswith('<Figure class="columns">\n<pre><code>')
    assert result.endswith("</code></pre>\n</Figure>\n<p>ipsum</p>\n")
    assert result.count("<Figure") == 1
    assert result.count("</Figure>") == 1
    assert "&lt;Figure&gt;" in result
    assert "&lt;/Figure&gt;" in result
    assert "{ .left }" in result


def test_component_tag_inside_inline_code():
    source = """<Note>
Use `<Figure>` or ``</Note>`` here.
</Note>
"""
    expected = """<Note>
<p>Use <code>&lt;Figure&gt;</code> or <code>&lt;/Note&gt;</code> here.</p>
</Note>
"""
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert result == expected


def test_component_closed_only_inside_code():
    """The only closing tag is inside a code block, so there is no component."""
    source = """<Card>

```
</Card>
```
"""
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert "</Card>" not in result
    assert "&lt;/Card&gt;" in result


def test_component_body_shares_the_page_state():
    """The links defined outside a component can be used inside it."""
    source = """<Card>
[the site][site]
</Card>

[site]: https://example.com
"""
    result = render_markdown(source, __file__=__file__)[0]
    print(result)
    assert '<a href="https://example.com">the site</a>' in result


def test_headings_inside_a_component_are_in_the_toc():
    source = """## Outside

<Card>
## Inside

<Card>
### Deeper
</Card>
</Card>

## After
"""
    result, env = render_markdown(source, __file__=__file__)
    print(result)
    assert '<h2 id="inside">Inside</h2>' in result
    assert env["toc_items"] == [
        (2, "outside", "Outside"),
        (2, "inside", "Inside"),
        (3, "deeper", "Deeper"),
        (2, "after", "After"),
    ]


def test_headings_inside_a_component_are_numbered():
    source = """## Outside

<Card>
## Inside
</Card>

## After
"""
    result, env = render_markdown(
        source, __file__=__file__, meta={"number_headers": True}
    )
    print(result)
    assert [text for _, _, text in env["toc_items"]] == [
        "1. Outside",
        "2. Inside",
        "3. After",
    ]


def test_no_toc_keeps_the_headings_of_a_component_out_of_the_toc():
    source = """## Outside

<Card no-toc class="x">
## Inside

<Card>
### Deeper
</Card>
</Card>

<Card title="has no-toc inside">
## Listed
</Card>

<Card no-toc />
"""
    result, env = render_markdown(
        source, __file__=__file__, meta={"number_headers": True}
    )
    print(result)
    # The attribute is not passed to the component
    assert '<Card class="x">' in result
    assert "<Card />" in result
    assert '<Card title="has no-toc inside">' in result
    # The headings are still there, with their ids, but not numbered
    assert '<h2 id="inside">Inside</h2>' in result
    assert '<h3 id="deeper">Deeper</h3>' in result
    assert env["toc_items"] == [
        (2, "outside", "1. Outside"),
        (2, "listed", "2. Listed"),
    ]


def test_autodoc_headings_are_in_the_toc():
    source = """## Before

<Autodoc src="tests.test_autodoc.sample_function" />

<Autodoc src="tests.test_autodoc.sample_function" level={{ 3 }} class="x" />

<Card no-toc>
<Autodoc src="tests.test_autodoc.sample_function" />
</Card>

## After
"""
    result, env = render_markdown(source, __file__=__file__)
    print(result)
    # The component is left as it is, to be rendered by Jx
    assert '<Autodoc src="tests.test_autodoc.sample_function" />' in result
    assert env["toc_items"] == [
        (2, "before", "Before"),
        (2, "sample_function", "sample_function"),
        (3, "sample_function", "sample_function"),
        (2, "after", "After"),
    ]


@pytest.mark.parametrize("opening, expected", [
    ("<Card />", {}),
    ('<Card a="1" b=\'x y\' c=z d/>', {"a": "1", "b": "x y", "c": "z", "d": True}),
    ('<Card\n  a="1 > 0"\n  b={{ 3 }}\n  c={{ foo }}\n>', {"a": "1 > 0", "b": 3}),
])
def test_parse_tag_attrs(opening, expected):
    assert parse_tag_attrs(opening, "Card") == expected


def test_component_with_expressions_in_its_attributes():
    """A `>` or a quote in an expression does not end the opening tag."""
    source = """
<Select
  items={{ [{'label': "it's"}, {'label': 'x'}] }}
  size={{ 3 if 2 > 1 else 0 }}
>
Hello *world*
</Select>
"""
    result, _ = render_markdown(source)
    assert result == (
        "<Select\n"
        """  items={{ [{'label': "it's"}, {'label': 'x'}] }}\n"""
        "  size={{ 3 if 2 > 1 else 0 }}\n"
        ">\n"
        "<p>Hello <em>world</em></p>\n"
        "</Select>\n"
    )


@pytest.mark.parametrize("source, expected", [
    (
        "An <Badge n={{ 1 }} /> here.",
        "<p>An <Badge n={{ 1 }} /> here.</p>\n",
    ),
    (
        "An <Badge items={{ [{'a': 2 > 1}] }} t=\"x\">some *text*</Badge> here.",
        "<p>An <Badge items={{ [{'a': 2 > 1}] }} t=\"x\">some <em>text</em></Badge> here.</p>\n",
    ),
    (
        "In code: `<Badge n={{ 1 }} />`.",
        "<p>In code: <code>&lt;Badge n={{ 1 }} /&gt;</code>.</p>\n",
    ),
])
def test_inline_component_with_expressions(source, expected):
    result, _ = render_markdown(source)
    assert result == expected


@pytest.mark.parametrize("source, expected", [
    ("Text {{ x }} here.", "<p>Text {{ x }} here.</p>\n"),
    ("{{x}} and {{ a }} {{ b }}", "<p>{{x}} and {{ a }} {{ b }}</p>\n"),
    ("A {{{ x }}} and a {{ {'a': 1} }}.", "<p>A {{{ x }}} and a {{ {'a': 1} }}.</p>\n"),
    ("A\n{{ x }}\n", "<p>A\n{{ x }}</p>\n"),
    # The attributes still work, also next to double braces
    ("A *word*{.cls} and {{ x }}.", '<p>A <em class="cls">word</em> and {{ x }}.</p>\n'),
    ("A <Badge n={{ 1 }} /> and {{ x }}.", "<p>A <Badge n={{ 1 }} /> and {{ x }}.</p>\n"),
])
def test_double_braces_in_the_text_are_kept(source, expected):
    result, _ = render_markdown(source)
    assert result == expected
