---
title: Images
icon: icons/image.svg
---

To add an image, use an exclamation mark (`!`), followed by the alt text in brackets, and the path or URL to the image asset in parentheses. You can optionally add a title in quotation marks after the path or URL.

<Example>
```md
![The San Juan Mountains are beautiful!](/assets/images/san-juan-mountains.jpg "San Juan Mountains")
```

![The San Juan Mountains are beautiful!](/assets/images/san-juan-mountains.jpg "San Juan Mountains")
</Example>

----

## Light and dark mode

You can show different images for light and dark color schemes by using the `only-light` or `only-dark` classes.

<Example>
```md
![Lamp diagram](/assets/images/diagram-light.png){ .only-light }
![Lamp diagram](/assets/images/diagram-dark.png){ .only-dark }
```

![Lamp diagram](/assets/images/diagram-light.png){ .only-light }
![Lamp diagram](/assets/images/diagram-dark.png){ .only-dark }
</Example>

If you don't want to have two versions of the image, you can instead use the `invert` class, which inverts
the colors of the image **only in dark mode**. It doesn't look great for some images, but it's good enough most of the time.

<Example>
```md
![Lamp diagram](/assets/images/diagram-light.png){ .invert }
```

![Lamp diagram](/assets/images/diagram-light.png){ .invert }
</Example>

----

## Image alignment

If the screen is wide enough, you can align images to the left or right by wrapping the content
in a `<Figure class="columns">` block.

<Figure class="columns">
![Alt text](/assets/images/image.png){ .invert .left }

```md
<Figure class="columns">
![Alt text](/assets/images/image.png){ .left }

Aliqua id elit sint ullamco cillum consequat.

Proident ad elit laboris consectetur duis sint
proident voluptate incididunt nulla excepteur
culpa tempor.
</Figure>
```
</Figure>

To center an image, just add the `center` class.

<Example>
```md
![Alt text](/assets/images/image.png){ .center }
```

![Alt text](/assets/images/image.png){ .invert .center }
</Example>

----

## Figures

The Markdown syntax doesn't provide native support for image captions, but you can use a `<Figure>` block:

<Example>
```md
<Figure caption="Image caption">
![Alt text](/assets/images/image.png)
</Figure>
```

<Figure caption="Image caption">
![Alt text](/assets/images/image.png)
</Figure>
</Example>

----

## Image links

To add a link to an image, enclose the Markdown for the image in brackets, and then add the link in parentheses.

<Example>

```md
[![Alt text](/assets/images/image.png "My title")](https://example.com/)
```

[![Alt text](/assets/images/image.png "My title"){ .invert }](https://example.com/)

</Example>

----

## Forcing image size

You can force an image to have a specific width and/or height by adding attributes. Set just one of them to resize the image while preserving its aspect ratio, or set both to distort it.

<Example>

```md
![Alt text](/assets/images/image.png "My title"){ width=100 }

![Alt text](/assets/images/image.png "My title"){ width=300 height=50 }
```

![Alt text](/assets/images/image.png "My title"){ .invert width=100 }

![Alt text](/assets/images/image.png "My title"){ .invert width=300 height=50 }
</Example>

----

## Lazy-loading images

Modern browsers provide [native support for lazy-loading images](https://caniuse.com/loading-lazy-attr) through the `loading=lazy` attribute, which falls back to normal eager-loading in browsers without support.

<Example>
```md
![Alt text](/assets/images/opengraph.png){ loading=lazy }
```

![Alt text](/assets/images/opengraph.png){ loading=lazy width=600 }
</Example>
