"""Odds and ends: the package logger and the progress messages."""

import logging
import random
import re
from pathlib import Path

from hecto import confirm


logger = logging.getLogger("writeadoc")
logger.setLevel(logging.WARNING)
logger.addHandler(logging.StreamHandler())


RANDOM_MESSAGES = [
    "Accessing hidden memories",
    "Activating hyperdrive",
    "Activating unknown hardware",
    "Adjusting the dilithium crystals",
    "Aligning the stars",
    "Bending the event horizon",
    "Bending the spoon",
    "Brewing fresh markdown",
    "Calibrating the flux capacitor",
    "Challenging everything",
    "Chasing Schrödinger's cat",
    "Counting the atoms in the universe",
    "Counting to 42 backwards",
    "Debating documentation as art",
    "Deciphering the matrix",
    "Decrypting nuclear codes",
    "Deterministically simulating the future",
    "Distilling beauty",
    "Distilling delight",
    "Distilling enjoyment",
    "Embedding energon cubes",
    "Exceeding the CPU quota",
    "Extracting meaning",
    "Filtering the ozone",
    "Finding a needle in a haystack",
    "Finding the meaning of life",
    "Fixing the ozone layer",
    "Folding sections with care",
    "Formatting with finesse",
    "Iodizing",
    "Iterating on the iteration",
    "Liquefying bytes",
    "Lowering the entropy",
    "Mixing metadata magic",
    "Merging the multiverse",
    "Optimizing the optimizer",
    "Optimizing for happiness",
    "Taking over the tri-state area",
    "Patching the space-time continuum",
    "Polishing the pixels",
    "Processing every third letter",
    "Rearranging the deck chairs on the Titanic",
    "Running with scissors",
    "Refactoring the universe",
    "Rendering emotional depth",
    "Rendering inspiration",
    "Reversing the bits polarity",
    "Revolving independence",
    "Reversing global warming",
    "Sandbagging expectations",
    "Self affirming",
    "Shaking",
    "Sifting through syntax",
    "Summoning the muses",
    "Swapping time and space",
    "Testing CO2 levels",
    "Tokenizing innovation",
]


def get_random_messages(num: int = 3) -> list[str]:
    return random.sample(RANDOM_MESSAGES, min(num, len(RANDOM_MESSAGES)))


# A non-relative import, like `{# import "layout.jx" as Layout #}`
RX_IMPORT = re.compile(r"""(\{#-?\s*import\s+)(["'])([^"'./][^"']*)\2""")


def update_theme(views_dir: Path) -> None:
    """
    Update the theme by moving the views files
    to the "theme" folder if one does not already exist.

    The imports of the moved views are updated as well, unless they are
    relative (`./layout.jx`), because those keep working after the move.

    Arguments:
        views_dir: The path to the users's views folder.
    """
    theme_dir = views_dir / "theme"
    if (
        not views_dir.is_dir()
        or theme_dir.is_dir()
        or not (views_dir / "page.jx").is_file()
    ):
        return

    files = [
        item
        for item in views_dir.iterdir()
        if item.is_file() and item.suffix in (".jx", ".json")
    ]
    names = {item.name for item in files}

    print(
        "WriteADoc now requires moving the theme files"
        f" from {views_dir / '*.jx'} to {theme_dir}"
    )
    try:
        accepted = confirm("Do it?")
    except EOFError:
        # Not an interactive session, there is nobody to ask
        accepted = False
    if not accepted:
        return

    def fix_import(match: re.Match) -> str:
        prefix, quote, name = match.groups()
        if name in names:
            name = f"theme/{name}"
        return f"{prefix}{quote}{name}{quote}"

    theme_dir.mkdir(parents=True)
    for item in files:
        target = theme_dir / item.name
        item.rename(target)
        if target.suffix == ".jx":
            source = target.read_text(encoding="utf-8")
            fixed = RX_IMPORT.sub(fix_import, source)
            if fixed != source:
                target.write_text(fixed, encoding="utf-8")
