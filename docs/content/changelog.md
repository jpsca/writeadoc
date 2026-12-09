---
title: Changelog
---

All notable changes to WriteADoc are documented in this file.

## 0.31

### Breaking changes

- The `:::` directives are gone. Admonitions, figures, tabs and the API documentation are now [components](/docs/components/), written as tags:

    - `::: note | Title` is now `<Note title="Title">`
    - `::: tab | Title` is now `<Tab title="Title">`
    - `::: figure | Caption` is now `<Figure caption="Caption">`
    - `::: div columns` is now `<Figure class="columns">`
    - `::: api path.to.object` is now `<Autodoc src="path.to.object" />`

- The options of `<Autodoc>` are attributes: `include`, `exclude` and `level`, plus `hide_members` and `hide_name` in place of `:show_members: false` and `:show_name: false`.
- The views of the theme live in `views/theme/`.

### Added

- **Components in the pages**. Any tag that starts with an uppercase letter is a Jx component, and its content is markdown. Import them in the metadata of a page, or for all of them with the new `global_imports` argument of `Docs`.
- **Expressions in the attributes of a component**, to pass values that are not strings: `<Select items={{ [1, 2, 3] }} />`.
- Components can be used in the middle of a paragraph.
- The `no-toc` attribute keeps the headers inside a component out of the table of contents.
- The headers rendered by `<Autodoc>` are listed in the table of contents of the page.
- The theme is included in the package. Your `views/theme/` folder only needs the files you want to change, and your `strings.json` is merged with the default one.
- New arguments of `Docs`: `importmap`, `extra_folders`, `pages_dir` and `compiled_dir`.

### Fixed

- Text between double braces, like `{{ name }}`, is no longer mangled in the pages.
