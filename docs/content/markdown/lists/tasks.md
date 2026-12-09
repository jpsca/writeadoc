---
title: Tasks Lists
icon: icons/list-check.svg
---

WriteADoc supports _Github Flavored Markdown_ (GFM) style task lists. They follow the same syntax as GFM.

Simply start each list item with a square bracket pair containing either a space (an unchecked item) or a `x` (a checked item).

<Example>
```md
- [X] item 1
  * [X] item A
  * [ ] item B  
    more text
    + [x] item a
    + [ ] item b
    + [x] item c
  * [X] item C
- [ ] item 2
- [ ] item 3
```

- [X] item 1
  * [X] item A
  * [ ] item B  
    more text
    + [x] item a
    + [ ] item b
    + [x] item c
  * [X] item C
- [ ] item 2
- [ ] item 3
</Example>