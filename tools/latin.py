"""Widths of the Latin font our DLL draws with (hook/font.c: Arial, height 14, average width 6; the game's font is 16 px
high), measured in the test copy by dump/survey/adv.py. Digits in texts with columns of spaces are 8 px instead."""
CELL = 8                                # half-width character of the game's font
ADV = [
    3, 3, 4, 6, 6, 9, 7, 3, 4, 4, 4, 6, 3, 4, 3, 3, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 3, 3, 6, 6, 6, 6,
    11, 7, 7, 8, 8, 7, 7, 9, 8, 3, 6, 7, 6, 9, 8, 9, 7, 9, 8, 7, 7, 8, 7, 10, 7, 7, 7, 3, 3, 3, 6,
    6, 4, 6, 6, 6, 6, 6, 3, 6, 6, 3, 3, 6, 3, 9, 6, 6, 6, 6, 4, 6, 3, 6, 6, 8, 6, 6, 6, 4, 3, 4, 6]                              # ' ' .. '~'


def width(s):
    """pixels of a text without columns"""
    return sum(ADV[ord(c) - 32] if ' ' <= c <= '~' else CELL if 'ｦ' <= c <= 'ﾟ' else 2 * CELL for c in s)
