"""What the file watcher decides to rebuild for, and what the server answers.

`start_server` and `start_observer` are loops that never return, so they are not
covered here; `ChangeHandler` and `DocsRequestHandler` hold the decisions they
exist to serve.
"""

import threading
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from writeadoc.devserver import ChangeHandler, DocsRequestHandler


@pytest.fixture
def rebuilds(tmp_path, monkeypatch):
    """Report the paths a handler rebuilt for, with `tmp_path` as the cwd."""
    monkeypatch.chdir(tmp_path)
    calls = []

    def build(*, path_filter=("content", "views")):
        handler = ChangeHandler(lambda: calls.append(True), path_filter)

        def fire(relative, *, as_bytes=False):
            before = len(calls)
            src = str(tmp_path / relative)
            handler.on_any_event(
                SimpleNamespace(
                    src_path=src.encode() if as_bytes else src,
                    event_type="modified",
                )  # type: ignore
            )
            return len(calls) > before

        return fire

    return build


class TestWhatTriggersARebuild:

    @pytest.mark.parametrize(
        "path",
        ["content/page.md", "views/theme/page.jx", "content/docs.py", "views/theme/deep/x.md"],
    )
    def test_watched_folders_and_extensions(self, rebuilds, path):
        assert rebuilds()(path) is True

    @pytest.mark.parametrize(
        "path",
        [
            "assets/style.css",  # outside the watched folders
            "build/index.html",
            "elsewhere/page.md",
        ],
    )
    def test_unwatched_folders_are_ignored(self, rebuilds, path):
        assert rebuilds()(path) is False

    @pytest.mark.parametrize("path", ["content/notes.txt", "content/image.png"])
    def test_unwatched_extensions_are_ignored(self, rebuilds, path):
        assert rebuilds()(path) is False

    def test_hidden_folders_are_ignored(self, rebuilds):
        """Editors keep swap files in dot folders, which would loop the build."""
        assert rebuilds()("content/.hidden/page.md") is False

    def test_hidden_files_are_ignored(self, rebuilds):
        assert rebuilds()("content/.page.md") is False

    def test_a_bytes_path_is_decoded(self, rebuilds):
        """watchdog reports bytes when the watched path was given as bytes."""
        assert rebuilds()("content/page.md", as_bytes=True) is True

    def test_the_watched_folders_are_configurable(self, rebuilds):
        fire = rebuilds(path_filter=("guides",))

        assert fire("guides/page.md") is True
        assert fire("content/page.md") is False

    def test_an_empty_filter_watches_nothing(self, rebuilds):
        """`str.startswith(())` is False, so the default `path_filter` is inert.

        `start_observer` always passes `("content", "views")`, so this only bites
        a caller that builds a `ChangeHandler` itself and relies on the default.
        """
        assert rebuilds(path_filter=())("anywhere/page.md") is False


def test_paths_are_relative_to_the_given_root_not_the_current_folder(tmp_path, monkeypatch):
    """`docs.py run` can be started from outside the project folder."""
    project = tmp_path / "project"
    monkeypatch.chdir(tmp_path)
    calls = []
    handler = ChangeHandler(lambda: calls.append(True), ("content",), root=project)

    handler.on_any_event(
        SimpleNamespace(
            src_path=str(project / "content" / "page.md"),
            event_type="modified",
        )  # type: ignore
    )

    assert calls == [True]


@pytest.fixture
def fetch(tmp_path):
    """Request a path from a server of `tmp_path`, returning status and body."""
    handler = partial(DocsRequestHandler, directory=str(tmp_path))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def get(path):
        url = f"http://127.0.0.1:{server.server_port}{path}"
        try:
            with urllib.request.urlopen(url) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode()

    yield get
    server.shutdown()
    server.server_close()


class TestMissingFiles:

    def test_the_not_found_page_is_served_with_a_404(self, tmp_path, fetch):
        (tmp_path / "index.html").write_text("home")
        (tmp_path / "not_found.html").write_text("custom 404")

        assert fetch("/") == (200, "home")
        assert fetch("/docs/missing/") == (404, "custom 404")

    def test_a_variant_answers_with_its_own_page(self, tmp_path, fetch):
        (tmp_path / "not_found.html").write_text("custom 404")
        (tmp_path / "es").mkdir()
        (tmp_path / "es" / "not_found.html").write_text("no encontrado")

        assert fetch("/es/docs/missing/") == (404, "no encontrado")
        assert fetch("/fr/docs/missing/") == (404, "custom 404")

    def test_a_missing_file_in_a_symlinked_folder(self, tmp_path, fetch):
        """In development, `assets` is a symlink out of the build folder."""
        build = tmp_path / "build"
        build.mkdir()
        (tmp_path / "not_found.html").write_text("custom 404")
        (tmp_path / "assets").symlink_to(build, target_is_directory=True)

        assert fetch("/assets/missing.css") == (404, "custom 404")

    def test_the_default_error_is_kept_without_a_not_found_page(self, tmp_path, fetch):
        status, body = fetch("/missing/")

        assert status == 404
        assert "Error response" in body
