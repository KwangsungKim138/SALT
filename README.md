# SALT

Selective Allophone-Level Tokenization (SALT) marks selected consonants in Korean pronunciation text so a text-to-speech model can distinguish allophones of the same phoneme. In the 12.75-hour KSS single-speaker experiment, the test-set character error rate was 3.30% with SALT-N, 3.74% with phoneme input, and 4.74% with grapheme input. [Kim et al. (2026)][salt-interspeech]

## Try SALT-N

Run this example from the repository root with Python 3.9 or later. The tokenizer uses only the standard library.

For `6년` (six years), text normalization (N2G) gives the spelling `육년`. Grapheme-to-phoneme conversion (G2P) gives `융년` because ㄱ is pronounced [ŋ] before ㄴ. The tokenizer takes `융년` as input. It does not perform N2G or G2P itself, so convert your text with your own tools first.

```python
from salt_tokenizer import tokenize

print(tokenize("융년", method="SALT-N"))
# ['ㅇ', 'ㅠ', 'ㅇᶜ', 'ㄴ', 'ㅕ', 'ㄴᶜ']
```

The `ᶜ` marks the two nasal codas, ㅇ in 융 and ㄴ in 년. The silent initial ㅇ in 융 stays untagged.

## Check your corpus first

`inspect_characters()` counts the characters of your text under four names: `hangul`, `whitespace`, `punctuation`, and `other`. Like `tokenize()`, it accepts a single utterance as a string. For example, `inspect_characters("오후 3시?")["other"]` tells you that this utterance contains the digit `3`. To get one combined character count for a corpus, pass the iterable of utterances to `inspect_characters()`. To get one token list per utterance, call `tokenize()` in a loop.

```python
from salt_tokenizer import inspect_characters, tokenize

pronunciations = ["가구.", "융년?"]
report = inspect_characters(pronunciations)
print(report["punctuation"])
# Counter({'.': 1, '?': 1})

for text in pronunciations:
    print(tokenize(text, method="SALT-N"))
# ['ㄱ', 'ㅏ', 'ㄱ', 'ㅜ', '.']
# ['ㅇ', 'ㅠ', 'ㅇᶜ', 'ㄴ', 'ㅕ', 'ㄴᶜ', '?']
```

If your utterances come from a one-pass iterator, a corpus-wide inspection consumes it. To inspect and tokenize in one pass, call both functions on each utterance inside the loop.

Any character under `other` means the corpus still needs text normalization (N2G). Digits, Latin letters, and other such characters have to be written as Hangul syllables or removed before `tokenize()` accepts the text. The same applies to each mark or symbol under `punctuation` that you do not want as a token. Write it in Hangul if it is read aloud, as `%` is, and remove it otherwise. Pass the marks you keep to `tokenize()` as `punctuation=`.

The report also counts characters under `hangul` and `whitespace`. An utterance can contain only allowed characters and still need G2P conversion.

## Why tag the consonants in 가구?

In this recording of **가구** (furniture), both syllables start with ㄱ, representing /k/. The first ㄱ is realized as voiceless [k], and the second as voiced [g] between vowels. The recording is transcribed as [kagu].

![Spectrogram of 가구 with waveform excerpts showing aperiodic noise for initial k and periodic voicing for medial g.](figures/kagu_acoustics.png)

The lower panels show the highlighted 50 ms windows on the same amplitude scale.

Both versions of `SALT-V` distinguish the two onsets. The published experiments used `v1` for methods with V. The default in this release is `v2`, whose effect on synthesis quality has yet to be evaluated. [Kim et al. (2026)][salt-interspeech] · [Kim (2026)][salt-thesis]

```python
from salt_tokenizer import tokenize

print(tokenize("가구", method="SALT-V", v_version="v1"))
# ['ㄱⁱ', 'ㅏ', 'ㄱ', 'ㅜ']

print(tokenize("가구", method="SALT-V", v_version="v2"))
# ['ㄱ', 'ㅏ', 'ㄱᵛ', 'ㅜ']
```

`SALT-N` tags only nasal codas and gives the same output with either V setting.

## Tag reference

SALT splits the Hangul syllables in the G2P output into jamo, the consonant and vowel letters of Hangul, and applies the tagging rules.

Each whitespace-delimited unit in that output is an *eojeol*. An *eojeol* is roughly a word, but it includes the particles and endings attached to the word, so `학교에서` (at school) is one *eojeol*. Its first syllable is the position described as *word-initial* in [Kim et al. (2026)][salt-interspeech].

The tables pair each token with a representative IPA realization and are adapted from the original onset and coda tables. [Kim et al. (2026, Tables 1–2)][salt-interspeech] · [Kim (2026, Tables 3.2–3.3)][salt-thesis]

### Onset voicing (V)

**`v1`** uses the voiced medial realization as the untagged base form and adds `ⁱ` to the selected *eojeol*-initial onsets as a voiceless cue. The higher frequency of medial voiced realizations reported for Korean corpora motivated this design. [Kim (2026, §3.3)][salt-thesis]

**`v2`** uses the typically voiceless *eojeol*-initial realization as the untagged base form and adds `ᵛ` to the selected *eojeol*-medial onsets as a voicing cue.

| Onset jamo | `v1` base · medial | `v1` tagged · initial | `v2` base · initial | `v2` tagged · medial |
| --- | --- | --- | --- | --- |
| ㄱ | `ㄱ` [ɡ] | `ㄱⁱ` [k] | `ㄱ` [k] | `ㄱᵛ` [ɡ] |
| ㄷ | `ㄷ` [d] | `ㄷⁱ` [t] | `ㄷ` [t] | `ㄷᵛ` [d] |
| ㅂ | `ㅂ` [b] | `ㅂⁱ` [p] | `ㅂ` [p] | `ㅂᵛ` [b] |
| ㅈ | `ㅈ` [dʑ] | `ㅈⁱ` [tɕ] | `ㅈ` [tɕ] | `ㅈᵛ` [dʑ] |
| ㅎ | `ㅎ` [ɦ] | `ㅎⁱ` [h] | `ㅎ` [h] | `ㅎᵛ` [ɦ] |

For example, in **안 되다**, the ㄷ in 되 can be voiced as [d] in connected speech. If G2P preserves the space, `v1` outputs `ㄷⁱ` there and `v2` outputs bare `ㄷ`. The table shows the typical sound associated with each token in the rule design.

### Palatalization (P)

The P rule attaches `ʲ` before ㅣ, ㅑ, ㅕ, ㅛ, ㅠ, ㅖ, ㅒ, or ㅟ. An asterisk marks a tense consonant, following [Kim et al. (2026, Table 1)][salt-interspeech] and [Kim (2026, Table 3.2)][salt-thesis].

| Onset jamo | Base token · IPA | Tagged token · IPA |
| --- | --- | --- |
| ㄴ | `ㄴ` [n] | `ㄴʲ` [ɲ] |
| ㄹ | `ㄹ` [ɾ] | `ㄹʲ` [ʎ] |
| ㅅ | `ㅅ` [s] | `ㅅʲ` [ɕ] |
| ㅆ | `ㅆ` [s\*] | `ㅆʲ` [ɕ\*] |

**Table correction.** [Kim et al. (2026, Table 1)][salt-interspeech] and [Kim (2026, Table 3.2)][salt-thesis] list `V` as the rule label for `ㄴ`. This is a typographical error. The correct label is `P` (palatalization), as indicated by the `ㄴʲ` tag.

### Coda realizations (C)

In Standard Korean, seven consonants can occur in syllable-final position (ㄱ, ㄴ, ㄷ, ㄹ, ㅁ, ㅂ, ㅇ). For example, `옷` in isolation is pronounced `옫`, so `SALT-C` receives `옫` and tags its final ㄷ as `ㄷᶜ`.

`C` tags all seven coda consonants, including the unreleased obstruents (O), nasals (N), and lateral (L). `N` tags only the nasals, and `NL` tags the nasals and the lateral. The onset reference column follows the `v1` convention. [Kim et al. (2026, Table 2)][salt-interspeech] · [Kim (2026, Table 3.3)][salt-thesis]

| Coda jamo | Group | Onset reference · IPA | Tagged coda · IPA |
| --- | --- | --- | --- |
| ㄱ | O | `ㄱ` [ɡ] | `ㄱᶜ` [k̚] |
| ㄴ | N | `ㄴ` [n] | `ㄴᶜ` [n̚] |
| ㄷ | O | `ㄷ` [d] | `ㄷᶜ` [t̚] |
| ㄹ | L | `ㄹ` [ɾ] | `ㄹᶜ` [l] |
| ㅁ | N | `ㅁ` [m] | `ㅁᶜ` [m̚] |
| ㅂ | O | `ㅂ` [b] | `ㅂᶜ` [p̚] |
| ㅇ | N | `ㅇ` (silent) | `ㅇᶜ` [ŋ] |

## Tokenizer input and output

Pass modern Hangul syllables as a single string, for example `"융년"`. `tokenize()` accepts precomposed syllables (NFC) and their canonical decomposition (NFD). A string of standalone compatibility jamo such as `"ㅇㅠㅇㄴㅕㄴ"` raises `ValueError`.

`tokenize()` also accepts whitespace and punctuation.

```python
from salt_tokenizer import tokenize

print(tokenize("안녕, 반가워!", method="SALT-VN"))
# ['ㅇ', 'ㅏ', 'ㄴᶜ', 'ㄴ', 'ㅕ', 'ㅇᶜ', ',', ' ', 'ㅂ', 'ㅏ', 'ㄴᶜ', 'ㄱᵛ', 'ㅏ', 'ㅇ', 'ㅝ', '!']
```

Whitespace separates *eojeols*, the word-like units described under [Tag reference](#tag-reference). Each run of whitespace between two *eojeols* becomes one space token `' '`, so the token sequence marks every *eojeol* boundary. Whitespace at the start or end of the string produces no token.

Punctuation means the characters in the `punctuation` argument, which defaults to `"!,.?"`. Each of them becomes one token. To keep other characters as tokens, pass the full set, for example `punctuation="!,.?…"`. Use `punctuation=""` to reject all punctuation while keeping spaces between *eojeols*. Punctuation has no effect on Rule V. In `.가구`, 가 is still *eojeol*-initial, and in `가,구`, 구 is still *eojeol*-medial.

Any other character raises `ValueError`. This includes digits and Latin letters that normalization missed, so they cannot drop out of the token sequence unnoticed.

### Choosing a method

`tokenize()` and `vocabulary()` require a case-sensitive `method=` keyword argument. For the `Grapheme` baseline, pass the N2G spelling (`육년`). For `Phoneme` and all SALT methods, pass the G2P pronunciation (`융년`).

The tokenizer does not run N2G or G2P. It reports some signs that a step was skipped. A character that is not a Hangul syllable, whitespace, or listed punctuation raises `ValueError`, which catches digits and Latin letters that N2G should have converted.

With `Phoneme` and the SALT methods, the tokenizer checks the text against two of the most regular pronunciation rules of Korean. Text that breaks either rule raises a `UserWarning`.

1. **Coda neutralization.** Only ㄱ, ㄴ, ㄷ, ㄹ, ㅁ, ㅂ, and ㅇ are pronounced in coda position, so `옷` is pronounced `옫`. Any coda outside the seven, such as the ㅅ in `옷`, raises the warning.
2. **Liaison.** Within an *eojeol*, a coda other than ㅇ moves to the onset of the next syllable when that syllable starts with the silent ㅇ. In `달이 아름답네요` (the moon is beautiful), `달이` is pronounced `다리`. A coda other than ㅇ directly before the onset ㅇ raises the warning. In this sentence it names `달이`.

The text is still tokenized, and a coda outside the seven stays untagged.

G2P output should also reflect the other pronunciation rules, including nasalization and lateralization. In the sentence above, nasalization changes `아름답네요` to `아름담네요`, so the whole sentence is pronounced `다리 아름담네요`. Lateralization changes `논리` (logic) to `놀리`. The tokenizer does not check for those. Spelling such as `아름답네요` or `논리` passes without a warning, so the absence of a warning does not show that the text has gone through G2P.

| `method` | Onsets tagged | Codas tagged |
| --- | --- | --- |
| `Grapheme` | None | None |
| `Phoneme` | None | None |
| `SALT-V` | Voicing | None |
| `SALT-C` | None | All seven coda consonants |
| `SALT-N` | None | Nasals (ㄴ, ㅁ, ㅇ) |
| `SALT-VC` | Voicing | All seven coda consonants |
| `SALT-VN` | Voicing | Nasals |
| `SALT-NL` | None | Nasals and lateral (ㄹ) |
| `SALT-VNL` | Voicing | Nasals and lateral |
| `SALT-VCP` | Voicing and palatalization | All seven coda consonants |

### Using SALT tokens in a TTS pipeline

To start from raw text, supply your N2G text normalizer and G2P converter as functions. Each takes a string and returns a string.

```python
from salt_tokenizer import tokenize


def tokenize_utterance(text, n2g, g2p, *, method, v_version="v2"):
    hangul = n2g(text)
    if method != "Grapheme":
        hangul = g2p(hangul)
    return tokenize(hangul, method=method, v_version=v_version)
```

With your own converters, `tokenize_utterance("가구", n2g, g2p, method="SALT-V", v_version="v1")` uses the V rule evaluated by [Kim et al. (2026)][salt-interspeech].

`tokenize()` returns one ordered list of token strings per utterance. Pass it to a text frontend that accepts the SALT symbols as tokens, or look up each item in your model's vocabulary if the model expects integer IDs. Treat each tagged jamo, such as `ㄱᵛ`, as one vocabulary entry. Use the same normalizer, G2P converter, SALT settings, and token-to-ID mapping for training and inference.

### Fine-tuning with an existing vocabulary

For `년`, the `Phoneme` baseline emits `["ㄴ", "ㅕ", "ㄴ"]` and `SALT-N` emits `["ㄴ", "ㅕ", "ㄴᶜ"]`. Both sequences contain three tokens. If the checkpoint already uses `ㄴ` and `ㅕ` as jamo tokens, keep their IDs and pretrained embeddings. If `ㄴᶜ` is missing, add it as a single vocabulary entry with its own ID. Apply the same check to the other symbols your chosen method emits.

For correctly preprocessed input, `vocabulary()` lists every token that `tokenize()` can emit with the same settings. The list starts with the space token, followed by the punctuation characters, the jamo, and the tagged jamo.

```python
from salt_tokenizer import vocabulary

tokens = vocabulary(method="SALT-N")

print(len(tokens))
# 48

print(tokens[:5], tokens[-3:])
# [' ', '!', ',', '.', '?'] ['ㄴᶜ', 'ㅁᶜ', 'ㅇᶜ']
```

Table 3 counts the distinct Hangul tokens observed in KSS. For `SALT-N`, the 43 observed tokens plus the space and four default punctuation marks give the 48 entries above. For `Grapheme`, 49 of the 51 possible jamo occurred in KSS. [Kim et al. (2026, Table 3)][salt-interspeech]

For `Phoneme` and the SALT methods, the list assumes G2P output, in which only the seven coda consonants occur. A consonant cluster such as `ㅄ` from unconverted text is not in the list.

For a model with a text embedding table, extend it as needed while preserving existing rows and special-token IDs. Train the new rows during fine-tuning. Verify that the model's text frontend maps each tagged jamo to its own single ID after any normalization (NFKC, for example, turns `ᶜ` into `c`) or subword processing. Save the updated vocabulary with the fine-tuned checkpoint.

### Training with a new vocabulary

When the model has no vocabulary yet, the position of each token in the `vocabulary()` list can serve as its ID.

```python
from salt_tokenizer import tokenize, vocabulary

token_to_id = {token: index for index, token in enumerate(vocabulary(method="SALT-N"))}

print([token_to_id[token] for token in tokenize("융년", method="SALT-N")])
# [16, 41, 47, 7, 30, 45]
```

In this mapping the space token has ID 0. If the model reserves ID 0 or other IDs for special tokens such as padding, put those tokens before the list, for example `["<pad>", *vocabulary(method="SALT-N")]`. Call `vocabulary()` and `tokenize()` with the same `method`, `v_version`, and `punctuation`. Save the mapping with the checkpoint and load it at inference. Rebuilding it with different settings would change the IDs.

## Citation

If you use SALT in your research, please cite [Kim et al. (2026)][salt-interspeech]. Please also cite [Kim (2026)][salt-thesis] (in Korean) if you draw on experiments or analyses reported only there.

If you release a model trained on data tokenized with SALT, I’d appreciate it if you linked to this repository in your model card.

### BibTeX

[ISCA Archive][salt-interspeech]

```bibtex
@inproceedings{kim26p_interspeech,
  title     = {{SALT: Selective Allophone-Level Tokenization for Korean Text-to-Speech Synthesis}},
  author    = {Kwangsung Kim and Cellik Adams and EunKyoung Jo},
  year      = {2026},
  booktitle = {{Interspeech 2026}},
  pages     = {2895--2899},
  doi       = {10.21437/Interspeech.2026-2055},
  issn      = {2958-1796},
}
```

## References

- Kim, Kwangsung. 2026. *A Study on Selective Allophone-Level Tokenization for Korean Text-to-Speech Synthesis* [한국어 텍스트-음성 변환을 위한 선별적 변이음 단위 토큰화 기법 연구]. Master's thesis, Sogang University (in Korean). [Sogang University dCollection][salt-thesis]
- Kim, Kwangsung, Cellik Adams, and EunKyoung Jo. 2026. “SALT: Selective Allophone-Level Tokenization for Korean Text-to-Speech Synthesis.” In *Proceedings of Interspeech 2026*, 2895–2899. DOI 10.21437/Interspeech.2026-2055. [ISCA Archive][salt-interspeech]

[salt-interspeech]: https://www.isca-archive.org/interspeech_2026/kim26p_interspeech.html
[salt-thesis]: https://dcollection.sogang.ac.kr/dcollection/srch/srchDetail/000000083450

## License

SALT is available for noncommercial use under the [SALT Research Source License](LICENSE.md). Its methods are the subject of Korean Patent Application No. 10-2026-0136338. The notes below summarize parts of the license. Where they differ from `LICENSE.md`, `LICENSE.md` prevails.

For Noncommercial Use, the license grants a patent license to make, use, and distribute the Software and Derived Materials, and to practice the inventions claimed in the Licensed Patents, whether or not using the Software (section 4). Section 1 defines the capitalized terms.

Commercial Use requires a separate license. To request one, see [section 10](LICENSE.md#10-commercial-licensing).

When you share text or vocabularies produced by SALT, or a speech synthesis model trained or fine-tuned on those data, inform recipients that commercial use requires a separate license from the SALT licensor (section 3, item 4). For a model card, you can use the following notice.

> Commercial use of this model requires a separate license from the SALT licensor.
