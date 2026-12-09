from writeadoc import Docs


pages = [
    {
        "title": "Quickstart",
        "pages": [
            "quickstart/setup.md",
            "quickstart/config.md",
            "quickstart/write.md",
        ]
    },
    {
        "title": "Markdown",
        "pages": [
            "markdown/blocks.md",
            "markdown/formatting.md",
            "markdown/links.md",
            "markdown/images.md",
            {
                "title": "Lists",
                "pages": [
                    "markdown/lists/unordered.md",
                    "markdown/lists/ordered.md",
                    "markdown/lists/tasks.md",
                ]
            },
            "markdown/code.md",
            "markdown/tables.md",
            "markdown/attributes.md",
            "markdown/html.md",
        ],
    },
    "components.md",
    "admonitions.md",
    "figures.md",
    "tabs.md",
    "autodoc.md",
    "languages.md",
    "versions.md",
    "api.md",
    "changelog.md",
]

docs = Docs(
    __file__,
    pages=pages,
    site={
        "name": "WriteADoc",
        "base_url": "https://writeadoc.scaletti.dev",
        "lang": "en",
        "version": "1.0",
        "description": "Documentation your users will love",
        "source_code": "https://github.com/jpsca/writeadoc/",
        "sponsors": {
            "gold": [
                {
                    "name": "Mercedes-Benz Group",
                    "handler": "mercedes-benz",
                }
            ]
        },
    },
    global_imports={
        "Example": "c/example.jx",
    },
)

if __name__ == "__main__":
    docs.cli()
