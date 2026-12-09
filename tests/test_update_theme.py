"""The migration of the views of a project to the `views/theme` folder."""
import pytest

from writeadoc.utils import update_theme


@pytest.fixture
def old_views(tmp_path):
    """The views of a project made before the `theme` folder existed."""
    views = tmp_path / "views"
    views.mkdir()
    (views / "page.jx").write_text('{# import "./layout.jx" as Layout #}\n<Layout />')
    (views / "layout.jx").write_text("<html>{{ content }}</html>")
    (views / "autodoc.md.jx").write_text(
        '{# import "autodoc.md.jx" as Autodoc #}\n{# import "other/thing.jx" as Thing #}'
    )
    (views / "strings.json").write_text("{}")
    (views / "notes.txt").write_text("not a view")
    (views / "partials").mkdir()
    (views / "partials" / "card.jx").write_text("<div></div>")
    return views


def answer(monkeypatch, value):
    """Reply to the prompt. An exception class is raised instead."""

    def fake_input(prompt=""):
        if isinstance(value, type):
            raise value
        return value

    monkeypatch.setattr("builtins.input", fake_input)


def no_prompt(monkeypatch):
    def fail(prompt=""):
        raise AssertionError("The user must not be asked")

    monkeypatch.setattr("builtins.input", fail)


def names(folder):
    return sorted(item.name for item in folder.iterdir())


def test_accepting_moves_the_views(old_views, monkeypatch):
    answer(monkeypatch, "y")

    update_theme(old_views)

    assert names(old_views) == ["notes.txt", "partials", "theme"]
    assert names(old_views / "theme") == [
        "autodoc.md.jx",
        "layout.jx",
        "page.jx",
        "strings.json",
    ]
    assert (old_views / "partials" / "card.jx").is_file()


def test_imports_of_moved_views_are_updated(old_views, monkeypatch):
    answer(monkeypatch, "y")

    update_theme(old_views)

    theme = old_views / "theme"
    # Relative imports keep working, so they are left alone
    assert '"./layout.jx"' in (theme / "page.jx").read_text()
    autodoc = (theme / "autodoc.md.jx").read_text()
    assert '{# import "theme/autodoc.md.jx" as Autodoc #}' in autodoc
    # Not one of the moved files
    assert '{# import "other/thing.jx" as Thing #}' in autodoc


@pytest.mark.parametrize("value", ["n", "no", "", EOFError])
def test_declining_moves_nothing(old_views, monkeypatch, value):
    """`EOFError` is what a non-interactive session, like CI, raises."""
    answer(monkeypatch, value)
    before = names(old_views)

    update_theme(old_views)

    assert names(old_views) == before
    assert not (old_views / "theme").exists()


def test_views_with_a_theme_folder_are_left_alone(old_views, monkeypatch):
    no_prompt(monkeypatch)
    (old_views / "theme").mkdir()
    before = names(old_views)

    update_theme(old_views)

    assert names(old_views) == before
    assert names(old_views / "theme") == []


def test_views_without_a_page_view_are_left_alone(old_views, monkeypatch):
    no_prompt(monkeypatch)
    (old_views / "page.jx").unlink()

    update_theme(old_views)

    assert not (old_views / "theme").exists()


def test_missing_views_folder(tmp_path, monkeypatch):
    no_prompt(monkeypatch)

    update_theme(tmp_path / "views")

    assert not (tmp_path / "views").exists()
