"""
# WriteaDoc Documentation

- `python docs.py run` to start a local server with live reload.
- `python docs.py build` to build the documentation for deployment.

"""
from writeadoc import Docs


pages = [
    "welcome.md",
]

docs = Docs(
    __file__,
    pages=pages,
    site={
        "name": "Project Name",
        "description": "Description of your project",
        "base_url": "https://project.example.com",
        "lang": "en",
        "version": "1.0",
        "source_code": "https://github.com/yourusername/yourproject/",
    },
    # It allows you to import JS files without needing to process them first with a bundler.
    # The values must be paths relative to the `assets/` folder or an URL.
    importmap = {
        "@hotwired/turbo": "js/vendor/turbo.js",
    }
)


if __name__ == "__main__":
    docs.cli()
