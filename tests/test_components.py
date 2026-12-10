"""Unit tests for the tag scanning behind `render_components`.

The end-to-end behavior is covered by the build tests.
These cover the scanning edge cases that are awkward to reach from a markdown
file: quoted `>`, tags nested inside a tag of the same name, and self-closing
tags.
"""

from pathlib import Path

import jx
import pytest

import writeadoc
from writeadoc.components import (
    find_closing_tag,
    find_expr_end,
    find_tag_end,
    protect_attr_exprs,
    protect_fill_tags,
    render_components,
)
from writeadoc.md import markdown_tag


IMPORTS = {"Card": "card.jx"}
BUILTIN_VIEWS = Path(writeadoc.__file__).parent / "views"


class TestFindTagEnd:

    def test_plain_tag(self):
        source = "<Card>body</Card>"
        assert find_tag_end(source, len("<Card")) == len("<Card>")

    def test_greater_than_inside_a_double_quoted_value_is_not_the_end(self):
        source = '<Card title="a > b">body</Card>'
        assert find_tag_end(source, len("<Card")) == source.index(">body") + 1

    def test_greater_than_inside_a_single_quoted_value_is_not_the_end(self):
        source = "<Card title='a > b'>body</Card>"
        assert find_tag_end(source, len("<Card")) == source.index(">body") + 1

    def test_unterminated_tag(self):
        assert find_tag_end('<Card title="oops', len("<Card")) == -1


class TestFindClosingTag:

    def test_matches_the_only_closing_tag(self):
        source = "<Card>body</Card>"
        start, end = find_closing_tag(source, "Card", len("<Card>"))
        assert source[start:end] == "</Card>"

    def test_skips_the_closing_tag_of_a_nested_tag_of_the_same_name(self):
        source = "<Card>outer <Card>inner</Card> tail</Card>"
        start, end = find_closing_tag(source, "Card", len("<Card>"))

        assert start == source.rindex("</Card>")
        assert source[start:end] == "</Card>"

    def test_a_nested_self_closing_tag_does_not_open_a_level(self):
        source = "<Card>before <Card /> after</Card>"
        start, _ = find_closing_tag(source, "Card", len("<Card>"))

        assert start == source.index("</Card>")

    def test_unclosed_tag(self):
        assert find_closing_tag("<Card>body", "Card", len("<Card>")) == (-1, -1)


class TestProtectFillTags:

    def test_fill_tags_inside_a_component_are_lifted(self):
        source = "<Card>{% fill title %}Hi{% endfill %}</Card>"
        result, fill_tags = protect_fill_tags(source, IMPORTS)

        assert [tag for _, tag in fill_tags] == ["{% fill title %}", "{% endfill %}"]
        for token, tag in fill_tags:
            assert token in result
            assert tag not in result

    def test_fill_tags_outside_a_component_are_left_alone(self):
        source = "{% fill title %}<Card>body</Card>"
        result, fill_tags = protect_fill_tags(source, IMPORTS)

        assert fill_tags == []
        assert result == source

    def test_a_self_closing_tag_has_no_body(self):
        """So a stray closing tag after it must not be taken as its own."""
        source = "<Card /> {% fill title %} </Card>"
        result, fill_tags = protect_fill_tags(source, IMPORTS)

        assert fill_tags == []
        assert result == source

    def test_source_without_jinja_tags_is_untouched(self):
        source = "<Card>body</Card>"
        assert protect_fill_tags(source, IMPORTS) == (source, [])

    def test_source_without_imports_is_untouched(self):
        source = "<Card>{% fill title %}Hi{% endfill %}</Card>"
        assert protect_fill_tags(source, {}) == (source, [])


def test_protect_fill_tags_keeps_what_follows_a_component():
    """The tags that are skipped (self-closing, or never closed) are not lost."""
    source = (
        "<Card>{% fill a %}x{% endfill %}</Card>"
        "<p>one <Card /> two</p><Card title='oops' /><p>three</p>"
    )
    protected, fill_tags = protect_fill_tags(source, IMPORTS)

    for token, tag in fill_tags:
        protected = protected.replace(token, tag)
    assert protected == source
    assert len(fill_tags) == 2


class TestFindExprEnd:

    @pytest.mark.parametrize("expr", [
        "{{ 3 }}",
        "{{ [{'a': 1}, {'b': 2}] }}",
        "{{ {'a': {'b': 1}} }}",
        "{{{'a': {'b': 1}}}}",
        "{{ 'a }} b' }}",
        '{{ "a \\" }} b" }}',
        "{{ 3 if 2 > 1 else 0 }}",
    ])
    def test_finds_the_closing_braces(self, expr):
        source = f"{expr} tail }}}}"
        assert find_expr_end(source, 2) == len(expr)

    @pytest.mark.parametrize("source", ["{{ 3", "{{ [1, 2 }}", "{{ 'oops }}", "{{ 3 } }"])
    def test_unterminated_expression(self, source):
        assert find_expr_end(source, 2) == -1


class TestProtectAttrExprs:

    def restore(self, protected, exprs):
        for token, expr in exprs:
            protected = protected.replace(token, expr)
        return protected

    def test_lifts_the_expressions_of_an_opening_tag(self):
        source = "<Card a={{ [1, 2] }} b = {{ {'x': {'y': 1}} }} c=\"z\">body</Card>"
        protected, exprs = protect_attr_exprs(source, IMPORTS)

        assert [expr for _, expr in exprs] == ["{{ [1, 2] }}", "{{ {'x': {'y': 1}} }}"]
        assert "{" not in protected
        assert self.restore(protected, exprs) == source

    def test_greater_than_inside_an_expression_is_not_the_end_of_the_tag(self):
        source = "<Card a={{ 2 > 1 }} b={{ 3 }} />"
        _, exprs = protect_attr_exprs(source, IMPORTS)

        assert [expr for _, expr in exprs] == ["{{ 2 > 1 }}", "{{ 3 }}"]

    @pytest.mark.parametrize("source", [
        # Not the value of an attribute
        "<Card>{{ x }}</Card>",
        "<p>{{ x }}</p>",
        # Inside a quoted value
        '<Card a="{{ x }}" />',
        # Not an imported component
        "<Other a={{ x }} />",
        # Malformed
        "<Card a={{ x }} b={{ oops",
        '<Card a={{ x }} b="oops',
    ])
    def test_anything_else_is_left_alone(self, source):
        assert protect_attr_exprs(source, IMPORTS) == (source, [])


class TestRenderComponents:
    """`render_components` returns the source of a Jx component wrapping the page."""

    @pytest.fixture
    def render(self, tmp_path):
        # A page imports the built-in components, so the catalog needs the
        # views of the package, and the `markdown` tag they use.
        (tmp_path / "views").mkdir()
        (tmp_path / "views" / "bare_layout.jx").write_text("{{ content }}")
        # Without an output folder, the compiled views are written beside
        # their sources: inside the package.
        catalog = jx.Catalog(
            tmp_path / "views",
            output=tmp_path / "compiled",
            tags={"markdown": markdown_tag},
        )
        catalog.add_folder(BUILTIN_VIEWS)

        def render(html: str) -> str:
            source = render_components(html, {"view": "bare_layout.jx"})
            (tmp_path / "views" / "page.jx").write_text(source)
            return str(catalog.render("page.jx"))

        return render

    def test_literal_braces_are_not_interpreted_as_jinja(self, render):
        html = "<pre>body { color: red }</pre>\n<p>{{ not_a_variable }}</p>"

        assert render(html).strip() == html

    def test_braces_survive_even_when_they_look_like_a_statement(self, render):
        html = "<pre>{% if x %}</pre>"

        assert render(html).strip() == html

    def test_expressions_in_the_attributes_of_a_component_are_evaluated(self, tmp_path):
        (tmp_path / "views").mkdir()
        (tmp_path / "views" / "bare_layout.jx").write_text("{{ content }}")
        (tmp_path / "views" / "select.jx").write_text(
            "{# def items, size=0 #}\n"
            '<select size="{{ size + 1 }}">'
            "{% for item in items %}<option>{{ item.label }}</option>{% endfor %}"
            "</select>{{ content }}"
        )
        html = (
            "<Select\n  items={{ [{'label': 'a > b'}, {'label': {'x': 1}}] }}\n  size={{ 2 }}\n>\n"
            "<p>{{ body }}</p>\n"
            "</Select>"
        )
        source = render_components(
            html,
            {"view": "bare_layout.jx", "imports": {"Select": "select.jx"}},
        )
        (tmp_path / "views" / "page.jx").write_text(source)
        catalog = jx.Catalog(
            tmp_path / "views",
            output=tmp_path / "compiled2",
            tags={"markdown": markdown_tag},
        )
        catalog.add_folder(BUILTIN_VIEWS)

        assert str(catalog.render("page.jx")).strip() == (
            '<select size="3"><option>a &gt; b</option>'
            "<option>{&#39;x&#39;: 1}</option></select>"
            "<p>{{ body }}</p>"
        )

    def test_the_title_of_a_tab_is_inline_markdown(self, render):
        html = render('<Tab title="**Tab** `1`">\n<p>Hi</p>\n</Tab>')

        assert '<label class="tabs-label"><strong>Tab</strong> <code>1</code></label>' in html

    def test_the_caption_of_a_figure_is_inline_markdown(self, render):
        html = render('<Figure caption="A **bold** caption">\n<p>Hi</p>\n</Figure>')

        assert "<figcaption>A <strong>bold</strong> caption</figcaption>" in html

    def test_the_page_is_wrapped_in_the_view_from_the_metadata(self):
        source = render_components("<p>Hi</p>", {"view": "theme/custom.jx"})

        assert '{# import "theme/custom.jx" as PageLayout #}' in source
        assert "<PageLayout>\n<p>Hi</p>\n</PageLayout>" in source


    def test_the_layout_import_stays_out_of_the_metadata(self):
        """The metadata is published as the front matter of the page."""
        meta = {"imports": {"Card": "card.jx"}}

        source = render_components("<Card />", meta)

        assert '{# import "card.jx" as Card #}' in source
        assert meta == {"imports": {"Card": "card.jx"}}


class TestUnterminatedTags:
    """Malformed input must be left alone rather than half-rewritten."""

    def test_an_opening_tag_that_never_closes(self):
        source = '<Card title="oops {% fill a %}'

        assert protect_fill_tags(source, IMPORTS) == (source, [])

    def test_a_body_that_never_closes(self):
        source = "<Card>{% fill a %}"

        assert protect_fill_tags(source, IMPORTS) == (source, [])

    def test_a_nested_tag_that_never_closes(self):
        source = '<Card>{% fill a %}<Card title="oops</Card>'
        result, fill_tags = protect_fill_tags(source, IMPORTS)

        assert fill_tags == []
        assert result == source

    def test_a_good_tag_after_a_broken_one_is_still_handled(self):
        source = "<Card>unclosed <Card>{% fill a %}</Card>"
        _, fill_tags = protect_fill_tags(source, IMPORTS)

        assert [tag for _, tag in fill_tags] == ["{% fill a %}"]
