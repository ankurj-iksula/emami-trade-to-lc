"""Module: extraction / is a document written in English.
Only English documents are read. A longer text with almost no common English or trade words, or
written mostly in another alphabet, is marked "not English"; its fields stay empty and the user types
them. A short or number-only text is never marked, because there is too little to judge.
Scope: BRD P-M10; default Q-P-M10-1 in docs/OPEN_QUESTIONS.md
"""

import re

# Fewest words needed to judge a text.
MIN_WORDS = 25
# Lowest share of known English words in an English document.
ENGLISH_SHARE = 0.05
# Highest share of letters outside the Latin alphabet in an English document.
FOREIGN_LETTERS = 0.3
# Last letter of the Latin alphabets (accents included).
LAST_LATIN = "\u024f"
# Small English words; words that other languages also use are left out on purpose.
GRAMMAR = (
    "the of and to in for is are be by with this that from at as or any all will shall we you our not has"
)
# Words of business letters.
LETTER = "have please find attached dear regards your name number date days bank year"
# Words of trade documents.
TRADE = (
    "seller buyer quantity price payment shipment vessel trade confirmation terms goods commodity tolerance"
)
# Words of logistics.
LOGISTICS = "origin delivery built flag insurance discharge loading"
# One entry per word.
ENGLISH_WORDS = frozenset(f"{GRAMMAR} {LETTER} {TRADE} {LOGISTICS}".split())


def is_english(text: str) -> bool:
    """Purpose:  Say whether a document can be read as English.
    Inputs:   text - the document's text.
    Output:   False only for a text long enough to judge that is clearly not English.
    Errors:   none.
    Security: none; the text is not stored or logged.
    Scope:    default Q-P-M10-1
    """
    # Words without digits.
    words = re.findall(r"[^\W\d_]+", text.lower())
    # Too little to judge counts as English; another alphabet can be judged from few words.
    return not other_alphabet("".join(words)) and (
        len(words) < MIN_WORDS or share(words, ENGLISH_WORDS.__contains__) >= ENGLISH_SHARE
    )


def other_alphabet(letters: str) -> bool:
    """Purpose:  Say whether a text is written mostly outside the Latin alphabet.
    Inputs:   letters - the letters of the text.
    Output:   True with enough letters to judge and too many foreign ones.
    Errors:   none.
    Security: none.
    Scope:    default Q-P-M10-1
    """
    # Enough letters, and the share of foreign ones.
    return len(letters) > MIN_WORDS and share(letters, LAST_LATIN.__lt__) > FOREIGN_LETTERS


def share(items, test) -> float:
    """Purpose:  The share of items that pass a test.
    Inputs:   items - a non-empty sequence; test - function(item) -> bool.
    Output:   0 to 1.
    Errors:   none for a non-empty sequence.
    Security: none.
    Scope:    default Q-P-M10-1
    """
    # Passing items over all items.
    return sum(map(test, items)) / len(items)
