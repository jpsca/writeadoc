---
title: Links
icon: icons/link.svg
---

To create a link, enclose the link text in brackets (e.g., [Duck Duck Go]), and then follow it immediately with the URL in parentheses (e.g., (https://duckduckgo.com)).

<Example>
```md
I like [Duck Duck Go](https://duckduckgo.com).
```

I like [Duck Duck Go](https://duckduckgo.com).
</Example>

You can optionally add a title to a link. This will appear as a tooltip when the user hovers over the link. To add a title, enclose it in quotation marks after the URL.

<Example>
```md
I like [Duck Duck Go](https://duckduckgo.com "Cuack").
```

I like [Duck Duck Go](https://duckduckgo.com "Cuack").
</Example>

----

## Quick links

To quickly turn a URL or email address into a link, enclose it in angle brackets.

<Example>
```md
<https://www.markdownguide.org>

<fake@example.com>
```

<https://www.markdownguide.org>

<fake@example.com>
</Example>

----

## Formatting Links

To emphasize links, add asterisks before and after the brackets and parentheses. To denote links as code, add backticks inside the brackets.

<Example>
```md
The **[WriteADoc website](https://writeadoc.scaletti.dev)**.

This is the *[Markdown Guide](https://www.markdownguide.org)*.

See the section on [`code`](#code).
```

The **[WriteADoc website](https://writeadoc.scaletti.dev)**.

This is the *[Markdown Guide](https://www.markdownguide.org)*.

See the section on [`code`](#code){id="code"}.
</Example>

----

## Attributes

You can add extra attributes to a link, like `target="blank"`, using the [attribute lists](/docs/markdown/attributes/) syntax.

<Example>
```md
[Opens in a new tab](https://www.python.org/){target="_blank"}
```

[Opens in a new tab](https://www.python.org/){target="_blank"}
</Example>