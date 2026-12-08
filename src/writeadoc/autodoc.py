import inspect
import re
import typing as t
from dataclasses import dataclass, field
from importlib import import_module
from textwrap import dedent

from docstring_parser import Docstring as ParsedDocstring
from docstring_parser import parse
from docstring_parser.common import (
    DocstringDeprecated,
    DocstringExample,
    DocstringParam,
    DocstringRaises,
    DocstringReturns,
)


RX_AUTODOC = re.compile(
    r"^:::\s*api(\s*\|)?\s+(?P<name>[^\n]+)(?:\n|$)"
    r"(?P<options>(?:\:[a-zA-Z0-9_-]+\: *[^\n]*\n+)*)"
    r"^:::",
    re.MULTILINE,
)
RX_FENCED = re.compile(r"\n```+.*?\n[\s\S]*?\n```+\n", re.MULTILINE)


@dataclass(slots=True)
class Docstring:
    name: str = ""
    symbol: str = ""
    label: str = ""
    signature: str = ""
    params: list["Docstring"] = field(default_factory=list)

    # First paragraph of the description
    short_description: str = ""
    # Rest of the description
    long_description: str = ""
    # The full description
    description: str = ""

    # Deprecation notes
    deprecation: DocstringDeprecated | None = None
    # A list of examples.
    examples: list[DocstringExample] = field(default_factory=list)
    # Return information.
    returns: DocstringReturns | None = None
    # A list of multiple return values.
    many_returns: list[DocstringReturns] = field(default_factory=list)
    # A list of exceptions that the function may raise.
    raises: list[DocstringRaises] = field(default_factory=list)

    # Inheritance information
    bases: list[str] = field(default_factory=list)
    # Attributes
    attrs: list["Docstring"] = field(default_factory=list)
    # Properties
    properties: list["Docstring"] = field(default_factory=list)
    # Methods
    methods: list["Docstring"] = field(default_factory=list)


class AutodocBlock(t.NamedTuple):
    """A `::: api` block found in a markdown source."""

    name: str
    options: dict[str, t.Any]
    start: int
    end: int


def render_autodoc(source: str, *, render: t.Callable) -> str:
    """Replace each `::: api` block of a markdown source by its documentation."""
    for block in reversed(find_autodocs_blocks(source)):
        options = dict(block.options)
        level = int(options.pop("level", 2))
        ds = autodoc(block.name, **options)
        frag = str(render(ds=ds, level=level)).strip()
        source = f"{source[:block.start]}{frag}{source[block.end:]}"

    return source.strip()


def find_autodocs_blocks(source: str) -> list[AutodocBlock]:
    """Find the `::: api` blocks that are not inside a fenced code block."""
    code_fences = [m.span() for m in RX_FENCED.finditer(source)]

    def is_inside_code_fence(pos: int) -> bool:
        return any(start <= pos < end for start, end in code_fences)

    return [
        AutodocBlock(m.group("name").strip(), parse_options(m), m.start(), m.end())
        for m in RX_AUTODOC.finditer(source)
        if not is_inside_code_fence(m.start())
    ]


def parse_options(m: re.Match[str]) -> dict[str, t.Any]:
    """Parse the `:key: value` lines of a block."""
    options: dict[str, t.Any] = {}
    for line in m.group("options").splitlines():
        line = line.strip()[1:]
        if not line:
            continue

        key, _, value = line.partition(":")
        value = value.strip()
        if value.lower() in ("true", "false"):
            options[key] = value.lower() == "true"
        elif value.isdigit():
            options[key] = int(value)
        else:
            options[key] = value

    return options


def autodoc(name: str, **options: t.Any) -> Docstring:
    """Document the object a dotted path points to. See `autodoc_obj`."""
    return autodoc_obj(resolve_name(name), **options)


def resolve_name(name: str) -> t.Any:
    """Import the object a dotted path points to.

    The path is a module followed by any number of attributes, like
    `package.module.function` or `package.module.Class.method`
    (`package.module.Class:method` is also accepted).
    The longest prefix that can be imported is the module.
    """
    parts = name.replace(":", ".").split(".")
    if len(parts) < 2 or not all(parts):
        raise ValueError(f"Invalid import path {name!r}")

    module = None
    module_name = ""
    for i in range(len(parts) - 1, 0, -1):
        module_name = ".".join(parts[:i])
        try:
            module = import_module(module_name)
        except ModuleNotFoundError as err:
            # Only keep looking if what is missing is (part of) this prefix.
            # A missing dependency inside an existing module is a real error.
            missing = err.name or ""
            if module_name != missing and not module_name.startswith(f"{missing}."):
                raise
            continue
        parts = parts[i:]
        break

    if module is None:
        raise ModuleNotFoundError(f"No module found for {name!r}")

    obj = module
    path = module_name
    for part in parts:
        try:
            obj = getattr(obj, part)
        except AttributeError:
            raise ValueError(f"{part!r} not found in {path!r}") from None
        path = f"{path}.{part}"

    return obj


def autodoc_obj(
    obj: t.Any,
    *,
    show_members: bool = True,
    show_name: bool = True,
    include: tuple[str, ...] = (),
    exclude: tuple[str, ...] = (),
) -> Docstring:
    if inspect.isclass(obj):
        return autodoc_class(
            obj,
            show_members=show_members,
            show_name=show_name,
            include=include,
            exclude=exclude,
        )
    if inspect.isfunction(obj) or inspect.ismethod(obj):
        return autodoc_function(obj, show_name=show_name)
    if isinstance(obj, property):
        name = getattr(obj.fget, "__name__", "")
        return autodoc_property(name, obj, show_name=show_name)
    return Docstring()


def autodoc_class(
    obj: t.Any,
    *,
    symbol: str = "class",
    show_members: bool = True,
    show_name: bool = True,
    include: tuple[str, ...] = (),
    exclude: tuple[str, ...] = (),
) -> Docstring:
    init = getattr(obj, "__init__", None)
    obj_name = obj.__name__
    ds = parse(obj.__doc__ or init.__doc__ or "")

    params = []
    attrs = []
    for param in ds.params:
        doc = autodoc_attr(param)
        if param.args[0] == "param":
            params.append(doc)
        elif param.args[0] == "attribute":
            attrs.append(doc)

    properties = []
    methods = []
    exclude_all = "*" in exclude
    if show_members:
        for name, value in inspect.getmembers(obj):
            if name in include:
                pass
            elif name.startswith("_") or exclude_all or name in exclude:
                continue
            if inspect.isfunction(value):
                methods.append(autodoc_function(value))
            elif isinstance(value, property):
                properties.append(autodoc_property(name, value))

    doc = Docstring(
        symbol=symbol if show_name else "",
        name=obj_name if show_name else "",
        signature=get_signature(obj_name, init),
        params=params,
        bases=[base.__name__ for base in obj.__bases__ if base.__name__ != "object"],
        attrs=attrs,
        properties=properties,
        methods=methods,
    )
    set_description(doc, ds.description)
    set_sections(doc, ds)
    return doc


def autodoc_function(
    obj: t.Any,
    *,
    show_name: bool = True,
    symbol: str = "",
) -> Docstring:
    obj_name = obj.__name__
    ds = parse(obj.__doc__ or "")

    if not symbol:
        if inspect.ismethod(obj):
            symbol = "method"
        elif inspect.iscoroutinefunction(obj):
            symbol = "async function"
        else:
            symbol = "function"

    doc = Docstring(
        symbol=symbol if show_name else "",
        name=obj_name if show_name else "",
        signature=get_signature(obj_name, obj),
        params=[autodoc_attr(param) for param in ds.params],
    )
    set_description(doc, ds.description)
    set_sections(doc, ds)
    return doc


def autodoc_property(
    name: str,
    obj: t.Any,
    *,
    show_name: bool = True,
    symbol: str = "attr",
) -> Docstring:
    ds = parse(obj.__doc__ or "")

    doc = Docstring(
        symbol=symbol if show_name else "",
        name=name if show_name else "",
        label="property",
    )
    set_description(doc, ds.description)
    set_sections(doc, ds)
    return doc


def autodoc_attr(
    attr: DocstringParam,
    *,
    show_name: bool = True,
    symbol: str = "attr",
) -> Docstring:
    if attr.type_name:
        name = f"{attr.arg_name}: {attr.type_name}"
    else:
        name = attr.arg_name

    doc = Docstring(
        symbol=symbol if show_name else "",
        name=name if show_name else "",
        label="attribute",
    )
    set_description(doc, attr.description)
    return doc


def set_description(doc: Docstring, description: str | None) -> None:
    """Fill in the description of `doc`: whole, and split in two."""
    doc.description = (description or "").strip()
    doc.short_description, doc.long_description = split_description(doc.description)


def set_sections(doc: Docstring, ds: ParsedDocstring) -> None:
    """Fill in `doc` with the sections of a parsed docstring, cleaned up."""
    if ds.deprecation:
        ds.deprecation.description = (ds.deprecation.description or "").strip()
    for meta in (ds.returns, *ds.raises, *ds.many_returns):
        if meta:
            meta.description = (meta.description or "").strip()
    for example in ds.examples:
        example.snippet = dedent(example.snippet or "").strip()
        example.description = dedent(example.description or "").strip()

    doc.deprecation = ds.deprecation
    doc.returns = ds.returns
    doc.raises = ds.raises
    doc.examples = ds.examples
    doc.many_returns = ds.many_returns


RX_SELF = re.compile(r"\bself\b,?\s*")


def get_signature(obj_name: str, obj: t.Any, max_width: int = 10) -> str:
    """The signature of a callable, without `self`.

    If it is longer than `max_width`, each parameter goes on its own line.
    """
    str_sig = inspect.signature(obj).format(max_width=max_width)
    return f"{obj_name}{RX_SELF.sub('', str_sig)}"


def split_description(description: str) -> tuple[str, str]:
    """Split a description into its first paragraph and the rest."""
    head, _, rest = description.partition("\n\n")
    return head, rest
