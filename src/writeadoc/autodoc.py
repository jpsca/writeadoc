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


@dataclass(slots=True)
class Docstring:
    name: str = ""
    # The id of its header, unique among the members of the documented object.
    # Empty if the name is hidden.
    id: str = ""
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


def autodoc(name: str, **options: t.Any) -> Docstring:
    """Document the object a dotted path points to. See `autodoc_obj`."""
    doc = autodoc_obj(resolve_name(name), **options)
    set_ids(doc)
    return doc


def set_ids(doc: Docstring, prefix: str = "") -> None:
    """Set the id of the header of a documented object, and of its members.

    The id of a member starts with the one of its owner, so the methods with
    the same name of two classes in a page do not collide.
    """
    # The name of an attribute can be followed by its type: `name: type`
    name = doc.name.partition(":")[0]
    slug = re.sub(r"[^\w]+", "-", name).strip("-").lower()
    if slug:
        doc.id = f"{prefix}{slug}"
        prefix = f"{doc.id}-"
    for member in (*doc.attrs, *doc.properties, *doc.methods):
        set_ids(member, prefix)


def autodoc_headings(attrs: dict[str, t.Any]) -> list[tuple[int, str, str]]:
    """The headers an `<Autodoc />` component is going to render.

    They are rendered by a view, after the markdown of the page, so this is
    how the table of contents of the page gets to know them.

    Arguments:
        attrs: The attributes of the component, as written in the page.

    Returns:
        The level, id and text of each header, in the order of the page.

    """
    try:
        level = int(attrs.get("level") or 2)
        doc = autodoc(
            str(attrs["src"]),
            hide_members=bool(attrs.get("hide_members", False)),
            hide_name=bool(attrs.get("hide_name", False)),
            include=tuple(str(attrs.get("include") or "").split()),
            exclude=tuple(str(attrs.get("exclude") or "").split()),
        )
    except Exception:
        # Whatever is wrong is reported when the component is rendered
        return []
    return list(iter_headings(doc, level))


def iter_headings(doc: Docstring, level: int) -> t.Iterator[tuple[int, str, str]]:
    if doc.id:
        yield level, doc.id, doc.name.partition(":")[0].strip()
    for member in (*doc.attrs, *doc.properties, *doc.methods):
        yield from iter_headings(member, level + 1)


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
    hide_members: bool = False,
    hide_name: bool = False,
    include: tuple[str, ...] = (),
    exclude: tuple[str, ...] = (),
) -> Docstring:
    if inspect.isclass(obj):
        return autodoc_class(
            obj,
            hide_members=hide_members,
            hide_name=hide_name,
            include=include,
            exclude=exclude,
        )
    if inspect.isfunction(obj) or inspect.ismethod(obj):
        return autodoc_function(obj, hide_name=hide_name)
    if isinstance(obj, property):
        name = getattr(obj.fget, "__name__", "")
        return autodoc_property(name, obj, hide_name=hide_name)
    return Docstring()


def autodoc_class(
    obj: t.Any,
    *,
    symbol: str = "class",
    hide_members: bool = False,
    hide_name: bool = False,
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
    if not hide_members:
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
        symbol="" if hide_name else symbol,
        name="" if hide_name else obj_name,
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
    hide_name: bool = False,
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
        symbol="" if hide_name else symbol,
        name="" if hide_name else obj_name,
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
    hide_name: bool = False,
    symbol: str = "attr",
) -> Docstring:
    ds = parse(obj.__doc__ or "")

    doc = Docstring(
        symbol="" if hide_name else symbol,
        name="" if hide_name else name,
        label="property",
    )
    set_description(doc, ds.description)
    set_sections(doc, ds)
    return doc


def autodoc_attr(
    attr: DocstringParam,
    *,
    hide_name: bool = False,
    symbol: str = "attr",
) -> Docstring:
    if attr.type_name:
        name = f"{attr.arg_name}: {attr.type_name}"
    else:
        name = attr.arg_name

    doc = Docstring(
        symbol="" if hide_name else symbol,
        name=name if not hide_name else "",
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
