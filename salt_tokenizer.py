"""Selective Allophone-Level Tokenization for preprocessed Korean text."""

# Copyright (c) 2026 Kwangsung Kim.
# SALT Research Source License. See LICENSE.md for the terms and patent notice.

import warnings
from collections import Counter
from collections.abc import Iterable
from typing import Literal, Optional, Union, get_args
from unicodedata import category, normalize

# The Unicode Hangul syllable block orders the three jamo positions this way.
_ONSETS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_NUCLEI = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_CODAS = ("", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")
_JAMO = frozenset(_ONSETS + _NUCLEI + "".join(_CODAS))

Method = Literal[
    "Grapheme",
    "Phoneme",
    "SALT-V",
    "SALT-C",
    "SALT-N",
    "SALT-VC",
    "SALT-VN",
    "SALT-NL",
    "SALT-VNL",
    "SALT-VCP",
]
_METHODS = get_args(Method)
_V_ONSETS = "ㄱㄷㅂㅈㅎ"
_V_TAGS = {"v1": "ⁱ", "v2": "ᵛ"}
_P_ONSETS = "ㄴㄹㅅㅆ"
_P_NUCLEI = "ㅣㅑㅕㅛㅠㅖㅒㅟ"
_CODAS_BY_RULE = {"C": "ㄱㄴㄷㄹㅁㅂㅇ", "N": "ㄴㅁㅇ", "L": "ㄹ"}


def tokenize(
    text: str,
    *,
    method: Method,
    v_version: Literal["v1", "v2"] = "v2",
    punctuation: str = "!,.?",
) -> list[str]:
    """Return a flat list of vocabulary tokens for one utterance.

    Pass method by keyword. Grapheme takes normalized spelling. Phoneme and the
    SALT methods take a Hangul pronunciation string from a G2P converter.
    Grapheme and Phoneme produce untagged jamo.

    V marks onset voicing contrasts and P marks onset palatalization.
    C marks all seven coda consonants of Standard Korean (ㄱ, ㄴ, ㄷ, ㄹ, ㅁ, ㅂ, ㅇ).
    N marks nasal codas and L marks coda ㄹ. For example, method="SALT-VN"
    tags onset voicing and nasal codas.

    Rule V defaults to v2, which adds ᵛ to selected eojeol-medial onsets.
    Choose v1 to mark selected eojeol-initial onsets with ⁱ.

    An eojeol is a unit delimited by whitespace, roughly a word with its
    particles and endings. Each run of whitespace between two eojeols
    becomes one space token. Leading and trailing whitespace is dropped.
    Each character in punctuation becomes one token and does not change which
    syllable is eojeol-initial. Any other character raises ValueError.
    Each tagged jamo is one token.

    Phoneme and the SALT methods warn about two signs of spelling that G2P
    output does not have. One is a coda other than the seven, which stays
    untagged. The other is a coda other than ㅇ before the onset ㅇ within an
    eojeol, as in `달이` for the pronunciation `다리` in `달이 아름답네요`.
    """
    _check_punctuation(punctuation)
    return [
        token
        for group in _token_groups(text, method, v_version, punctuation)
        for token in group
        if token
    ]


def vocabulary(
    *,
    method: Method,
    v_version: Literal["v1", "v2"] = "v2",
    punctuation: str = "!,.?",
) -> list[str]:
    """Return the token inventory for correctly preprocessed input.

    The list starts with the space token, followed by the punctuation
    characters, the consonant jamo, the vowel jamo, and the tagged jamo.
    Use the position of a token in this list as its ID, or add the tokens
    that an existing vocabulary lacks.

    Grapheme includes the consonant clusters that occur in spelling, such as ㄳ.
    Phoneme and the SALT methods expect G2P output, in which only the seven
    coda consonants of Standard Korean occur.
    """
    rules, tagged_codas = _active_rules(method, v_version)
    _check_punctuation(punctuation)
    consonants = list(_ONSETS)
    if method == "Grapheme":
        consonants += [coda for coda in _CODAS if coda and coda not in _ONSETS]
    tagged = []
    if "V" in rules:
        tagged += [onset + _V_TAGS[v_version] for onset in _V_ONSETS]
    if "P" in rules:
        tagged += [onset + "ʲ" for onset in _P_ONSETS]
    tagged += [coda + "ᶜ" for coda in _CODAS_BY_RULE["C"] if coda in tagged_codas]
    return [" ", *dict.fromkeys(punctuation), *consonants, *_NUCLEI, *tagged]


def inspect_characters(texts: Union[str, Iterable[str]]) -> dict[str, Counter[str]]:
    """Count characters by type in one utterance or across a corpus.

    Pass a string for one utterance or an iterable of strings for one combined
    report. The input can be inspected before or after normalization.
    The result maps four names to a Counter of characters:

    hangul       Modern Hangul syllables, which tokenize() splits into jamo.
    whitespace   Whitespace, which separates eojeols.
    punctuation  Punctuation marks and symbols. Pass the ones to keep as
                 tokens in the punctuation argument of tokenize().
    other        Everything else, such as digits, Latin letters, Hanja, kana,
                 and standalone jamo. Normalize these to Hangul syllables.
    """
    if isinstance(texts, str):
        texts = [texts]
    report: dict[str, Counter[str]] = {
        name: Counter() for name in ("hangul", "whitespace", "punctuation", "other")
    }
    for text in texts:
        for char in normalize("NFC", text):
            if _is_syllable(char):
                name = "hangul"
            elif char.isspace():
                name = "whitespace"
            elif category(char)[0] in "PS":
                name = "punctuation"
            else:
                name = "other"
            report[name][char] += 1
    return report


def _token_groups(
    text: str,
    method: Method,
    v_version: str,
    punctuation: Optional[str],
) -> list[list[str]]:
    # punctuation=None keeps syllable groups only, with no space tokens.
    rules, tagged_codas = _active_rules(method, v_version)
    keep_separators = punctuation is not None
    if not isinstance(text, str):
        raise TypeError(
            f"text must be a string, got {type(text).__name__}. "
            "Pass one utterance at a time."
        )
    tag_initial = v_version == "v1"
    expects_pronunciation = method != "Grapheme"
    groups = []
    spelling_evidence = ""

    for index, eojeol in enumerate(normalize("NFC", text).split()):
        if keep_separators and index > 0:
            groups.append([" "])
        is_initial = True
        previous = previous_coda = ""
        for char in eojeol:
            if keep_separators and char in punctuation:
                groups.append([char])
                # A converter may not carry a coda over across punctuation.
                previous = previous_coda = ""
                continue
            if not _is_syllable(char):
                raise ValueError(_unexpected_character(char, punctuation))
            onset, nucleus, coda = _split_syllable(char)
            if expects_pronunciation and not spelling_evidence:
                if coda and coda not in _CODAS_BY_RULE["C"]:
                    spelling_evidence = (
                        f"{char!r} has the coda {coda!r}. G2P output has only "
                        "the codas ㄱ, ㄴ, ㄷ, ㄹ, ㅁ, ㅂ, and ㅇ."
                    )
                elif onset == "ㅇ" and previous_coda not in ("", "ㅇ"):
                    spelling_evidence = (
                        f"{previous + char!r} has the coda {previous_coda!r} "
                        "before the onset ㅇ. G2P output moves such a coda to "
                        "the onset of the next syllable."
                    )
            previous, previous_coda = char, coda
            if "V" in rules and onset in _V_ONSETS and is_initial == tag_initial:
                onset += _V_TAGS[v_version]
            if "P" in rules and onset in _P_ONSETS and nucleus in _P_NUCLEI:
                onset += "ʲ"
            if coda in tagged_codas:
                coda += "ᶜ"
            groups.append([onset, nucleus, coda])
            is_initial = False

    if spelling_evidence:
        # stacklevel=3 attributes the warning to the caller of the public function.
        warnings.warn(
            f"{method} takes G2P output, but {spelling_evidence} Check that the "
            "text was converted to its pronunciation. It was tokenized as given.",
            stacklevel=3,
        )
    return groups


def _active_rules(method: Method, v_version: str) -> tuple[str, set[str]]:
    if not isinstance(method, str):
        raise TypeError(
            f"method must be a string, got {type(method).__name__}. "
            f"Choose from {', '.join(_METHODS)}."
        )
    if method not in _METHODS:
        raise ValueError(
            f"Unknown method {method!r}. Choose from {', '.join(_METHODS)}. "
            "Names are case-sensitive. See 'Choosing a method' in the README."
        )
    if v_version not in _V_TAGS:
        raise ValueError(f"Unknown V rule version {v_version!r}. Choose 'v1' or 'v2'.")

    # The suffix lists the active rules (e.g. VN). The baselines have no suffix.
    rules = method.partition("-")[2]
    # A set, so that the empty coda of an open syllable never matches.
    tagged_codas = set("".join(_CODAS_BY_RULE.get(rule, "") for rule in rules))
    return rules, tagged_codas


def _check_punctuation(punctuation: str) -> None:
    if not isinstance(punctuation, str):
        raise TypeError(
            "punctuation must be a string of characters such as '!,.?', "
            f"got {type(punctuation).__name__}."
        )
    for char in punctuation:
        if char.isspace() or _is_syllable(char) or char in _JAMO:
            raise ValueError(
                f"punctuation cannot contain whitespace or Hangul, found {char!r}."
            )


def _unexpected_character(char: str, punctuation: Optional[str]) -> str:
    if punctuation is None:
        return (
            f"Expected modern Hangul syllables and whitespace, found {char!r}."
        )
    return (
        f"Expected modern Hangul syllables, whitespace, or one of the punctuation "
        f"characters {punctuation!r}, found {char!r}. Normalize the text to Hangul, "
        "or add the character to punctuation= to keep it as a token. "
        "inspect_characters() lists the characters of a corpus by type."
    )


def _is_syllable(char: str) -> bool:
    return "가" <= char <= "힣"


def _split_syllable(syllable: str) -> tuple[str, str, str]:
    onset_nucleus_index, coda_index = divmod(ord(syllable) - ord("가"), len(_CODAS))
    onset_index, nucleus_index = divmod(onset_nucleus_index, len(_NUCLEI))
    return _ONSETS[onset_index], _NUCLEI[nucleus_index], _CODAS[coda_index]
