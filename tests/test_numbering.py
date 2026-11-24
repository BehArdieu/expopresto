"""Numérotations de type Word."""

from core.numbering import join_marker, marker


def test_decimal_roman_and_letters() -> None:
    assert marker(1, "1. 2. 3.") == "1."
    assert marker(2, "1) 2) 3)") == "2)"
    assert marker(4, "I. II. III.") == "IV."
    assert marker(4, "i. ii. iii.") == "iv."
    assert marker(3, "A. B. C.") == "C."
    assert marker(3, "a. b. c.") == "c."
    assert marker(1, "Sans numéro") == ""


def test_outline_numbers_use_the_parent() -> None:
    assert marker(2, "1.1  1.2  1.3", parent=3) == "3.2"
    assert join_marker(2, "a. b. c.", "Captage") == "b. Captage"
    assert join_marker(1, "Sans numéro", "Captage") == "Captage"
