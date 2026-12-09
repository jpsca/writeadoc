---
title: Admonitions
icon: icons/admonition.svg
---

Admonitions, also known as _call-outs_, are an excellent choice for including
side content without significantly interrupting the document flow.

**This is a builtin component, you don't have to import them to use it in your pages.**

<Note title="Some title">
Hi, this _is_ an admonition box.
</Note>

## Syntax

```md
<Admonition type="note" title="Some title">
Hi, this _is_ an admonition box.
</Admonition>
```

or, directly:

```md
<Note title="Some title">
Hi, this _is_ an admonition box.
</Note>
```

----

## Supported types

WriteADoc includes these default types: `<Note>`, `<Tip>`, `<Warning>`, `<Error>`, `<WIP>`, and `<New>`.

You can also use `<Admonition type="...">` for a custom type.

<Note>
Lorem ipsum dolor sit amet, consectetur
adipiscing elit. Nulla et
euismod nulla. Curabitur feugiat, tortor non consequat finibus, justo
purus auctor massa, nec semper lorem quam in massa.
</Note>

<Tip>
Lorem ipsum dolor sit amet, consectetur
adipiscing elit. Nulla et
euismod nulla. Curabitur feugiat, tortor non consequat finibus, justo
purus auctor massa, nec semper lorem quam in massa.
</Tip>

<Warning>
Lorem ipsum dolor sit amet, consectetur
adipiscing elit. Nulla et
euismod nulla. Curabitur feugiat, tortor non consequat finibus, justo
purus auctor massa, nec semper lorem quam in massa.
</Warning>

<Error>
Lorem ipsum dolor sit amet, consectetur
adipiscing elit. Nulla et
euismod nulla. Curabitur feugiat, tortor non consequat finibus, justo
purus auctor massa, nec semper lorem quam in massa.
</Error>

<WIP>
Lorem ipsum dolor sit amet
</WIP>

<New>
Lorem ipsum dolor sit amet, consectetur
adipiscing elit. Nulla et
euismod nulla. Curabitur feugiat, tortor non consequat finibus, justo
purus auctor massa, nec semper lorem quam in massa.
</New>

----

## Collapsible admonitions

If you add an `open` or `closed` option, the admonition is rendered as a
details/summary block with a small toggle on the right side:

```md
<Note title="Some summary" open>
Some content
</Note>
```

will render as:

<Note title="Some summary" open>
Some content
</Note>

If you wish to specify a details block as closed (not collapsed), simply use the `closed` attribute.

```md
<Note title="Some summary" closed>
Some content
</Note>
```

will render as:

<Note title="Some summary" closed>
Some content
</Note>
