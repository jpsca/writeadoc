"""The local server and file watcher behind `writeadoc run`."""

import os
import time
from collections.abc import Callable
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from watchdog.events import (
    FileCreatedEvent,
    FileDeletedEvent,
    FileModifiedEvent,
    FileMovedEvent,
    FileSystemEventHandler,
)
from watchdog.observers import Observer


__all__ = ("start_server", "start_observer")


def start_server(build_folder: str) -> None:
    """Run a simple HTTP server to serve files from the specified directory."""
    # Create a handler that serves files from build_folder
    port = 8000
    handler = partial(DocsRequestHandler, directory=build_folder)
    server = ThreadingHTTPServer(("0.0.0.0", port), handler)
    print(f"Serving docs on http://localhost:{port}/\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


class DocsRequestHandler(SimpleHTTPRequestHandler):
    """Serve the built files, answering a missing one with `not_found.html`.

    The page used is the nearest one above the requested path, so a variant
    built under a prefix answers with its own.
    """

    def send_error(self, code, message=None, explain=None):
        page = self.find_not_found_page() if code == HTTPStatus.NOT_FOUND else None
        if page is None:
            return super().send_error(code, message, explain)

        body = page.read_bytes()
        self.send_response(HTTPStatus.NOT_FOUND)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def find_not_found_page(self) -> Path | None:
        # Not resolved: `assets` is a symlink out of the build folder.
        root = Path(self.directory)
        folder = Path(self.translate_path(self.path)).parent
        for parent in (folder, *folder.parents):
            if not parent.is_relative_to(root):
                break
            page = parent / "not_found.html"
            if page.is_file():
                return page
        return None


def start_observer(
    path, run_callback: Callable, *, path_filter: tuple[str, ...] = ("content", "views")
) -> None:
    """Start a file system observer to watch for changes."""
    event_handler = ChangeHandler(run_callback, path_filter, root=path)
    observer = Observer()
    # Watch directory and all subfolders
    observer.schedule(
        event_handler,
        path,
        recursive=True,
        event_filter=[
            FileDeletedEvent,
            FileModifiedEvent,
            FileCreatedEvent,
            FileMovedEvent,
        ],
    )
    observer.start()
    print("Watching for changes. Press Ctrl+C to exit.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


class ChangeHandler(FileSystemEventHandler):
    """Rebuild when a source file changes in one of the watched folders.

    Arguments:
        run_callback: Called to rebuild.
        path_filter: The folders to watch, relative to `root`.
        root: The project folder. The current folder by default.

    """

    def __init__(
        self,
        run_callback: Callable,
        path_filter: tuple[str, ...] = (),
        *,
        root: str | os.PathLike | None = None,
    ):
        super().__init__()
        self.run_callback = run_callback
        self.path_filter = path_filter
        self.root = os.fspath(root) if root else os.getcwd()

    def on_any_event(self, event):
        rel_path = os.path.relpath(os.fsdecode(event.src_path), self.root)

        if not rel_path.startswith(self.path_filter):
            return

        # Check for file changes in current dir or non-hidden subfolders
        if rel_path.endswith((".py", ".jx", ".md")) and not any(
            part.startswith(".") for part in rel_path.split(os.sep)
        ):
            print(f"File changed ({event.event_type}):", rel_path)
            self.run_callback()
            print("Watching for changes. Press Ctrl+C to exit.")
