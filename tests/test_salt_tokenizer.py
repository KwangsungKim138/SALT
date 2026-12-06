"""Tests for salt_tokenizer. Run from the repository root:

python -m unittest discover -s tests
"""

import contextlib
import io
import re
import unittest
import warnings
from collections import Counter
from pathlib import Path
from unicodedata import normalize

from salt_tokenizer import _token_groups, inspect_characters, tokenize, vocabulary

ONSETS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
NUCLEI = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
SEVEN_CODAS = "ㄱㄴㄷㄹㅁㅂㅇ"
# For each method: the codas it tags, and how many Hangul tokens it has.
METHODS = {
    "Grapheme": ("", 51),
    "Phoneme": ("", 40),
    "SALT-V": ("", 45),
    "SALT-C": (SEVEN_CODAS, 47),
    "SALT-N": ("ㄴㅁㅇ", 43),
    "SALT-VC": (SEVEN_CODAS, 52),
    "SALT-VN": ("ㄴㅁㅇ", 48),
    "SALT-NL": ("ㄴㄹㅁㅇ", 44),
    "SALT-VNL": ("ㄴㄹㅁㅇ", 49),
    "SALT-VCP": (SEVEN_CODAS, 56),
}
PRONUNCIATION_METHODS = [method for method in METHODS if method != "Grapheme"]
SYLLABLES = [chr(code) for code in range(ord("가"), ord("힣") + 1)]


def tokens(text):
    """Split an expected token sequence. An underscore stands for the space token."""
    return [" " if token == "_" else token for token in text.split()]


def open_syllable(onset, nucleus):
    return SYLLABLES[(ONSETS.index(onset) * len(NUCLEI) + NUCLEI.index(nucleus)) * 28]


class Readme(unittest.TestCase):
    def test_code_blocks_print_what_their_comments_show(self):
        readme = Path(__file__).parent.parent / "README.md"
        blocks = re.findall(r"```python\n(.*?)```", readme.read_text("utf-8"), re.DOTALL)
        self.assertTrue(blocks)
        for block in blocks:
            shown = [line[2:] for line in block.splitlines() if line.startswith("# ")]
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                exec(block, {})
            self.assertEqual(printed.getvalue().splitlines(), shown, block)


class Rules(unittest.TestCase):
    def test_v_tags_five_onsets_by_position(self):
        for onset in ONSETS:
            twice = open_syllable(onset, "ㅏ") * 2
            initial = onset + "ⁱ" if onset in "ㄱㄷㅂㅈㅎ" else onset
            medial = onset + "ᵛ" if onset in "ㄱㄷㅂㅈㅎ" else onset
            self.assertEqual(
                tokenize(twice, method="SALT-V", v_version="v1"),
                [initial, "ㅏ", onset, "ㅏ"],
            )
            self.assertEqual(
                tokenize(twice, method="SALT-V", v_version="v2"),
                [onset, "ㅏ", medial, "ㅏ"],
            )

    def test_v_version_defaults_to_v2_and_only_changes_v_methods(self):
        for method in METHODS:
            v1 = tokenize("가구를 다시 사다", method=method, v_version="v1")
            v2 = tokenize("가구를 다시 사다", method=method, v_version="v2")
            self.assertEqual(tokenize("가구를 다시 사다", method=method), v2, method)
            self.assertEqual(v1 != v2, "V" in method.partition("-")[2], method)
        self.assertEqual(vocabulary(method="SALT-V")[-1], "ㅎᵛ")

    def test_p_tags_four_onsets_before_eight_nuclei(self):
        for onset in ONSETS:
            for nucleus in NUCLEI:
                palatalized = onset in "ㄴㄹㅅㅆ" and nucleus in "ㅣㅑㅕㅛㅠㅖㅒㅟ"
                self.assertEqual(
                    tokenize(open_syllable(onset, nucleus), method="SALT-VCP"),
                    [onset + "ʲ" if palatalized else onset, nucleus],
                )

    def test_coda_tags_by_method(self):
        for method, (tagged, _) in METHODS.items():
            # 가 with each of the seven codas in turn.
            groups = _token_groups("각간갇갈감갑강", method, "v2", None)
            self.assertEqual(
                [coda for _, _, coda in groups],
                [coda + "ᶜ" if coda in tagged else coda for coda in SEVEN_CODAS],
                method,
            )

    def test_grapheme_keeps_spelling(self):
        self.assertEqual(tokenize("값", method="Grapheme"), tokens("ㄱ ㅏ ㅄ"))

    def test_missing_coda_is_not_a_token(self):
        # 6년 된 가구 (six-year-old furniture) is pronounced 융년 된 가구.
        self.assertEqual(
            tokenize("융년 된 가구", method="SALT-VN", v_version="v1"),
            tokens("ㅇ ㅠ ㅇᶜ ㄴ ㅕ ㄴᶜ _ ㄷⁱ ㅚ ㄴᶜ _ ㄱⁱ ㅏ ㄱ ㅜ"),
        )
        self.assertNotIn("", tokenize("융년 된 가구", method="SALT-VN", v_version="v1"))


class Separators(unittest.TestCase):
    def test_whitespace_between_eojeols_becomes_one_space_token(self):
        for text in ("새 가구", "새  가구", " 새 가구 ", "새\n가구", "새\t \u3000가구"):
            self.assertEqual(
                tokenize(text, method="Phoneme"), tokens("ㅅ ㅐ _ ㄱ ㅏ ㄱ ㅜ"), repr(text)
            )
        self.assertEqual(tokenize(" \n", method="Phoneme"), [])
        self.assertEqual(tokenize("", method="Phoneme"), [])

    def test_punctuation_is_a_token_and_does_not_affect_rule_v(self):
        cases = [
            (".가구", "v1", ". ㄱⁱ ㅏ ㄱ ㅜ"),
            (".가구", "v2", ". ㄱ ㅏ ㄱᵛ ㅜ"),
            ("가,구", "v1", "ㄱⁱ ㅏ , ㄱ ㅜ"),
            ("가,구", "v2", "ㄱ ㅏ , ㄱᵛ ㅜ"),
            ("다시 ... 가자!", "v2", "ㄷ ㅏ ㅅ ㅣ _ . . . _ ㄱ ㅏ ㅈᵛ ㅏ !"),
        ]
        for text, v_version, expected in cases:
            self.assertEqual(
                tokenize(text, method="SALT-V", v_version=v_version),
                tokens(expected),
                (text, v_version),
            )

    def test_punctuation_argument_replaces_the_default_marks(self):
        self.assertEqual(
            tokenize("가구…", method="SALT-V", punctuation="!,.?…"),
            tokens("ㄱ ㅏ ㄱᵛ ㅜ …"),
        )
        self.assertEqual(
            tokenize("새 가구", method="SALT-N", punctuation=""),
            tokens("ㅅ ㅐ _ ㄱ ㅏ ㄱ ㅜ"),
        )
        with self.assertRaises(ValueError):
            tokenize("새 가구!", method="SALT-N", punctuation="")

    def test_nfd_input_gives_the_same_tokens(self):
        self.assertEqual(
            tokenize(normalize("NFD", "융년 된 가구"), method="SALT-VN"),
            tokenize("융년 된 가구", method="SALT-VN"),
        )


class Errors(unittest.TestCase):
    def test_characters_that_are_not_listed(self):
        for text in ("6년", "AI", "가구…", "ㅋㅋ", "漢", "가\u200b구"):
            with self.assertRaises(ValueError, msg=repr(text)) as raised:
                tokenize(text, method="SALT-N")
            self.assertIn("punctuation=", str(raised.exception))
            self.assertIn("inspect_characters()", str(raised.exception))

    def test_method_and_v_version(self):
        cases = [
            (ValueError, lambda: tokenize("융년", method="salt-n")),
            (ValueError, lambda: vocabulary(method="SALT-X")),
            (TypeError, lambda: tokenize("융년", method=None)),
            (TypeError, lambda: tokenize("융년", "SALT-N")),
            (ValueError, lambda: tokenize("융년", method="SALT-V", v_version="v3")),
            (ValueError, lambda: vocabulary(method="SALT-V", v_version="v3")),
        ]
        for index, (error, call) in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(error):
                call()

    def test_punctuation_must_be_a_string_without_whitespace_or_hangul(self):
        cases = [(" ", ValueError), ("가", ValueError), ("ㅋ", ValueError)]
        cases += [(None, TypeError), (["!", "?"], TypeError)]
        for punctuation, error in cases:
            with self.assertRaises(error, msg=repr(punctuation)):
                tokenize("새 가구", method="SALT-N", punctuation=punctuation)
            with self.assertRaises(error, msg=repr(punctuation)):
                vocabulary(method="SALT-N", punctuation=punctuation)

    def test_text_must_be_one_string(self):
        with self.assertRaisesRegex(TypeError, "one utterance"):
            tokenize(["융년", "가구"], method="SALT-N")


class SpellingWarnings(unittest.TestCase):
    def test_pronunciation_methods_warn_about_spelling(self):
        # 새 옷 (new clothes) and 다 먹어 (eat it all) are spelling.
        # Their pronunciations are 새 옫 and 다 머거.
        cases = [
            ("새 옷", "'옷' has the coda 'ㅅ'"),
            ("다 먹어", "'먹어' has the coda 'ㄱ'"),
        ]
        for text, evidence in cases:
            for method in PRONUNCIATION_METHODS:
                with self.assertWarns(UserWarning) as caught:
                    tokenize(text, method=method)
                self.assertIn(evidence, str(caught.warning), method)
                self.assertIn(method, str(caught.warning))
                # The warning points at the calling line.
                self.assertEqual(caught.filename, __file__)

    def test_every_coda_outside_the_seven_warns(self):
        for word in ("값", "있다", "낮", "꽃", "부엌", "밭", "앞", "좋다", "밖"):
            with self.assertWarns(UserWarning, msg=word):
                tokenize(word, method="SALT-N")

    def test_text_is_tokenized_as_given_with_one_warning(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            # 밥을 먹었다 (ate a meal) is spelling. The warning names 밥을 only.
            result = tokenize("밥을 먹었다", method="SALT-C")
        self.assertEqual(result, tokens("ㅂ ㅏ ㅂᶜ ㅇ ㅡ ㄹᶜ _ ㅁ ㅓ ㄱᶜ ㅇ ㅓ ㅆ ㄷ ㅏ"))
        self.assertEqual(len(caught), 1)
        self.assertIn("'밥을'", str(caught[0].message))

    def test_no_warning(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            for method in PRONUNCIATION_METHODS:
                # Coda ㅇ stays in place before the onset ㅇ.
                tokenize("영어 공부", method=method)
                # No coda moves across a space or punctuation.
                tokenize("밥 안 머거", method=method)
                tokenize("물,우유", method=method)
            tokenize("밥을 먹었다", method="Grapheme")


class Vocabulary(unittest.TestCase):
    def test_size_and_order(self):
        for method, (_, size) in METHODS.items():
            for v_version in ("v1", "v2"):
                listed = vocabulary(method=method, v_version=v_version)
                self.assertEqual(len(listed), 1 + 4 + size, (method, v_version))
        listed = vocabulary(method="SALT-VCP", v_version="v1", punctuation="??…")
        self.assertEqual(listed[:4], [" ", "?", "…", "ㄱ"])
        self.assertEqual(
            listed[-16:],
            tokens("ㄱⁱ ㄷⁱ ㅂⁱ ㅈⁱ ㅎⁱ ㄴʲ ㄹʲ ㅅʲ ㅆʲ ㄱᶜ ㄴᶜ ㄷᶜ ㄹᶜ ㅁᶜ ㅂᶜ ㅇᶜ"),
        )

    def test_lists_exactly_what_tokenize_emits(self):
        # G2P output has no coda or one of the seven coda consonants.
        pronounced = [
            syllable
            for syllable in SYLLABLES
            if _token_groups(syllable, "Grapheme", "v2", None)[0][2] in ("", *SEVEN_CODAS)
        ]
        for method in METHODS:
            syllables = SYLLABLES if method == "Grapheme" else pronounced
            # Each syllable occurs eojeol-initially and, after 가, eojeol-medially.
            text = " ".join(f"{syllable} 가{syllable}" for syllable in syllables)
            for v_version in ("v1", "v2"):
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    emitted = tokenize(text + " !,.?", method=method, v_version=v_version)
                listed = vocabulary(method=method, v_version=v_version)
                self.assertEqual(set(emitted), set(listed), (method, v_version))


class InspectCharacters(unittest.TestCase):
    def test_four_kinds(self):
        report = inspect_characters("오후 3시~4시? ㅋㅋ")
        self.assertEqual(list(report), ["hangul", "whitespace", "punctuation", "other"])
        self.assertEqual(report["hangul"], Counter("오후시시"))
        self.assertEqual(report["whitespace"], Counter("  "))
        self.assertEqual(report["punctuation"], Counter("~?"))
        self.assertEqual(report["other"], Counter("34ㅋㅋ"))
        for char in "A漢かЯ":
            self.assertEqual(inspect_characters(char)["other"], Counter(char))

    def test_one_string_many_strings_and_nfd_give_the_same_report(self):
        texts = ["오후 세 시?", "새 가구."]
        expected = inspect_characters("".join(texts))
        self.assertEqual(inspect_characters(texts), expected)
        self.assertEqual(inspect_characters(iter(texts)), expected)
        self.assertEqual(
            inspect_characters(normalize("NFD", text) for text in texts), expected
        )


if __name__ == "__main__":
    unittest.main()
