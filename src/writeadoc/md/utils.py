import typing as t

from mistune.util import escape_url, safe_entity


URL_ATTRS = ("href", "src", "action", "formaction")


def quote(text: str) -> str:
    if '"' in text:
        if "'" in text:
            text = text.replace('"', "&quot;")
            return f'"{text}"'
        else:
            return f"'{text}'"
    return f'"{text}"'


def escape_value(name: str, value: str) -> str:
    """Escape attribute value."""
    if name in URL_ATTRS:
        value = escape_url(value)
    else:
        value = safe_entity(value)
    return value


def render_attrs(attrs: dict[str, t.Any]) -> str:
    """Render a dictionary of attributes to a string suitable for HTML attributes.

    A true value renders as a property, without a value, and a false one is
    left out. The attributes come first, sorted, and then the properties.
    """
    properties = []
    attributes = {}
    for name, value in attrs.items():
        name = name.replace("_", "-")
        str_value = str(value)
        if str_value.lower() == "false":
            continue
        if str_value.lower() == "true":
            properties.append(name)
        else:
            attributes[name] = quote(escape_value(name, str_value))

    html_attrs = [f"{name}={value}" for name, value in sorted(attributes.items())]
    html_attrs.extend(sorted(set(properties)))
    return f" {' '.join(html_attrs)}" if html_attrs else ""
