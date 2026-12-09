---
title: Custom Components
icon: icons/cube.svg
---

Beyond the markdown syntax, you can extend it using custom _components_ and use them in your pages as if they were HTML tags.

A component is a Jx view: a `.jx` file in the `views` folder of your project. WriteADoc include a few of them by default:

- [Admonitions](./admonition): `<Note>`, `<Tip>`, `<Warning>`, `<Error>`, `<WIP>`, and `<New>`
- [`<Figure>`](./figure)
- [`<Tab>`](./tabs)
- [`<Autodoc>`](./autodoc)

----

## Writing a component

Add a file to the `views` folder. For example, `views/c/card.jx`:

```html+jinja
{# def title, tone="plain" #}
{#css css/card.css #}
{#js js/card.js #}

<section {{ attrs.render(class="card card--" ~ tone) }}>
  <h4>{{ title }}</h4>
  {{ content }}
</section>
```

- The `{# def ... #}` line declares the arguments of the component. Those without a default value, like `title`, are required.
- `attrs` holds any other attribute the component is used with, like `id` or `class`. Call `attrs.render()` to print them.
- `content` is what was written between the opening and the closing tags.
- Any css or js you declare must be an absolute URL or relative to `/assets/`.

----

## Using a component in a page

To use a component in a page, import it in the metadata of that page, giving it a name. The name must start with an uppercase letter, and the path is relative to the `views` folder.

```md
---
title: My page
imports:
  Card: c/card.jx
---

<Card title="Hello" tone="loud" id="first">
This is the **content** of the card.
</Card>
```

That page is rendered as:

```html
<section class="card card--loud" id="first">
  <h4>Hello</h4>
  <p>This is the <strong>content</strong> of the card.</p>
</section>
```

A component without content is written as a self-closing tag: `<Card title="Hello" />`.

### Global imports

Importing the same component in every page gets old quickly. To make a component available in all of them, add it to the `global_imports` argument of `Docs`:

```python {title="docs.py"}
docs = Docs(
    __file__,
    pages=pages,
    site={...},
    global_imports={
        "Card": "c/card.jx",
        "Example": "c/example.jx",
    },
)
```

Like in the metadata of a page, each entry is the name of the component and its path, relative to the `views` folder.

If a page imports a component with the same name as a global one, the page wins. In the same way, an import named like a builtin component, such as `Note` or `Figure`, replaces it.

### Attributes

The value of an attribute must be between quotes. An attribute without a value is `True`:

```md
<Card title="Hello" featured />
```

A page is not a view, so you cannot use expressions like `{{ ... }}` in it: braces are always plain text. An argument that is not a string gets it as text, and it is up to the component to convert it, for example with `{{ level|int }}`.

----

## The content is markdown

What you write inside a component is markdown, like the rest of the page. It is rendered before the component gets it, so the component only has to print `{{ content }}`.

For that to happen, the component must be a block of its own: its opening tag starts a line, and nothing follows its closing tag in that line.

```md
<Card title="Hello">
- A list
- inside a card
</Card>
```

The tags written inside the code of that content are text, so you can show how to use a component from inside another one:

````md
<Card title="Usage">
```md
<Card title="Hello" />
```
</Card>
````

A component can also be used in the middle of a paragraph. In that case, its content is rendered as the rest of the paragraph: with the inline syntax, like `**bold**`, but without blocks.

```md
This feature is <Badge>new in **1.0**</Badge>.
```

### Markdown in the attributes

The attributes are not rendered as markdown. If you want one to be, use the `markdown` tag in the component:

```html+jinja
{# def caption="" #}

<figure {{ attrs.render() }}>
  <figcaption>{% markdown %}{{ caption }}{% endmarkdown %}</figcaption>
  {{ content }}
</figure>
```

Do not use it with `content`, that is already rendered.

----

## Slots

A component can have other places to fill, besides its content. Declare them in the component with `slot`:

```html+jinja
{# def title #}

<section {{ attrs.render(class="card") }}>
  <h4>{{ title }}</h4>
  {{ content }}
  <footer>{% slot footer %}No footer{% endslot %}</footer>
</section>
```

and fill them in the page with `fill`. What is inside the `slot` is used when the page does not fill it.

```md
<Card title="Hello">
The content of the card.

{% fill footer %}
The *footer* of the card.
{% endfill %}
</Card>
```

Write the `fill` and `endfill` tags in a line of their own. What is between them is markdown too.

----

## Nested components

You can nest directives to add, for example, a `<Note>` inside an `<Figure>`:

```md
<Figure caption="A note">
<Note>Hello</Note>
</Figure>
```

<Figure caption="A note">
<Note>Hello</Note>
</Figure>

## Headers inside a component

The headers written inside a component are part of the page, so they are listed in its table of contents.

To keep them out of it, add the `no-toc` attribute to the component. It applies to the components nested inside it too.

```md
<Note no-toc>
## This header is not in the table of contents
</Note>
```
