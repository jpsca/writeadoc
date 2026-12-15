---
title: Tabs
icon: icons/tab.svg
---

Some parts of your documentation might become clear by organzing them in tabs, such as language-specific code snippets (e.g., tabs for Python, JavaScript, etc.) or an example that uses several files (e.g. a tabs for HTML, CSS, and JavaScript of a component)

A tab is defined using the `<Tab>` block syntax. Tabs should also specify the tab title in the header. Consecutive tabs will automatically be grouped.

**This is a builtin component, you don't have to import them to use it in your pages.**

<Example>
```md
<Tab title="Tab 1 title">
Tab 1 content
</Tab>

<Tab title="Tab 2 title">
Tab 2 content
</Tab>
```

<Tab title="Tab 1 title">
Tab 1 content
</Tab>

<Tab title="Tab 2 title">
Tab 2 content
</Tab>
</Example>

If you want to have two tab containers right after each other, you can use the `new` option that will force the specified tab to start a brand new tab container.

<Example>
```md
<Tab title="Tab A title">
Tab A content
</Tab>

<Tab title="Tab B title">
Tab B content
</Tab>

<Tab title="Tab C Title" new>
Will be part of a separate, new tab group.
</Tab>
```

<Tab title="Tab A title">
Tab A content
</Tab>

<Tab title="Tab B title">
Tab B content
</Tab>

<Tab title="Tab C title" new>
Will be part of a separate, new tab group.
</Tab>
</Example>

If desired, you can specify a tab to be selected by default with the `selected` option.

<Example>
```md
<Tab title="Tab 1 title">
Tab 1 content
</Tab>

<Tab title="Tab 2 title" selected>
Tab 2 should be selected by default.
</Tab>
```

<Tab title="Tab 1 title">
Tab 1 content
</Tab>

<Tab title="Tab 2 title" selected>
Tab 2 should be selected by default.
</Tab>
</Example>
