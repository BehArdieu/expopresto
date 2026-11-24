"""Numérotations de plan, sur le modèle des listes Word."""

PART_NUMBERINGS = (
    "Sans numéro",
    "1. 2. 3.",
    "1) 2) 3)",
    "I. II. III.",
    "i. ii. iii.",
    "A. B. C.",
    "a. b. c.",
)
SUB_NUMBERINGS = PART_NUMBERINGS + ("1.1  1.2  1.3",)
DEFAULT_PART_NUMBERING = "1. 2. 3."
DEFAULT_SUB_NUMBERING = "a. b. c."

_ROMAN = (
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
)


def marker(index: int, style: str, parent: int | None = None) -> str:
    """Retourne le numéro Word du rang demandé, ou une chaîne vide."""
    if index < 1 or style == "Sans numéro":
        return ""
    if style == "1. 2. 3.":
        return f"{index}."
    if style == "1) 2) 3)":
        return f"{index})"
    if style == "I. II. III.":
        return f"{_roman(index)}."
    if style == "i. ii. iii.":
        return f"{_roman(index).lower()}."
    if style == "A. B. C.":
        return f"{_letters(index)}."
    if style == "a. b. c.":
        return f"{_letters(index).lower()}."
    if style == "1.1  1.2  1.3":
        if parent:
            return f"{parent}.{index}"
        return f"{index}."
    return f"{index}."


def join_marker(index: int, style: str, text: str, parent: int | None = None) -> str:
    """Place le numéro devant le texte, sans rien ajouter s'il n'y en a pas."""
    number = marker(index, style, parent)
    if not number:
        return text
    return f"{number} {text}"


def _roman(value: int) -> str:
    result = []
    remaining = value
    for amount, glyph in _ROMAN:
        while remaining >= amount:
            result.append(glyph)
            remaining -= amount
    return "".join(result)


def _letters(value: int) -> str:
    letters = ""
    remaining = value
    while remaining:
        remaining, rest = divmod(remaining - 1, 26)
        letters = chr(65 + rest) + letters
    return letters
