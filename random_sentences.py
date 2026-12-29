#!/usr/bin/env python3
"""Generate random, pronounceable sentences from random_word.py.

Sentence and word lengths are sampled from simple per-language profiles based
on published averages (sentence lengths: Zhou et al., Cognitive Science 2025,
news corpora; word lengths: FILMS/OpenSubtitles token means, OSF preprint
2024). The --language option selects length statistics only; word shapes come
from random_word.py's American-English multigraph tables.

Usage:

  random_sentences.py [WORDS_PER_SENTENCE] [--count N]
                     [--language LANG] [--min-words N] [--max-words N]
                     [--question-chance N] [--exclamation-chance N]
                     [--char-repetition-chance N] [--max-char-repetitions N]
  random_sentences.py -h

Examples:
  random_sentences.py
  random_sentences.py 12 --count 3 --language de
  random_sentences.py --question-chance 0.1 --exclamation-chance 0.1
  random_sentences.py --char-repetition-chance 0.05 --max-char-repetitions 30

"""

from __future__ import annotations

import argparse
import random
from contextlib import suppress

import random_word

# Mean sentence length in words (Zhou et al., Cognitive Science 2025, news).
# Mean word length in characters (FILMS/OpenSubtitles token averages, 2024).
# Standard deviations and clamps are simple approximations for a realistic
# spread around the published means.
PROFILE_KEYS = ("sentence_mean", "sentence_sd", "word_mean", "word_sd")
_PROFILE_ROWS = {
    "en": (17.9, 7.0, 4.1, 1.8),
    "de": (14.4, 6.0, 4.8, 2.0),
    "fr": (19.6, 7.5, 4.5, 1.9),
    "es": (21.7, 8.0, 4.4, 1.9),
    "it": (19.5, 7.5, 4.7, 2.0),
    "pt": (19.3, 7.5, 4.4, 1.9),
    "nl": (16.0, 6.5, 4.2, 1.8),
}
LANGUAGE_PROFILES: dict[str, dict[str, float]] = {
    language: dict(zip(PROFILE_KEYS, row, strict=True))
    for language, row in _PROFILE_ROWS.items()
}


def _build_mix_profile() -> dict[str, float]:
    """Average the per-language profiles into a mixed profile."""
    count = len(LANGUAGE_PROFILES)
    return {
        key: sum(profile[key] for profile in LANGUAGE_PROFILES.values()) / count
        for key in PROFILE_KEYS
    }


LANGUAGE_PROFILES["mix"] = _build_mix_profile()

DEFAULT_MIN_WORDS = 3
DEFAULT_MAX_WORDS = 40
MIN_WORD_CHARS = 2
MAX_WORD_CHARS = 14
# Measured: random_word.generate_word(n) yields about 1.2 * n + 1.1 characters.
CHARS_PER_MULTIGRAPH = 1.2
CHARS_BASE = 1.1
MAX_LENGTH_TRIES = 30

# Reuse random_word's validators so both scripts accept the same ranges.
_chance_type = (
    random_word._char_repetition_chance  # noqa: SLF001  # pylint: disable=W0212
)
_repetitions_type = (
    random_word._max_char_repetitions  # noqa: SLF001  # pylint: disable=W0212
)

EXAMPLES = """\
examples:
  random_sentences.py
      one sentence, sampled word count, mixed-language length profile
  random_sentences.py 12 --count 3
      three sentences of 12 words each, joined by spaces on one line
  random_sentences.py --min-words 5 --max-words 15
      sampled sentence length limited to 5-15 words
  random_sentences.py --language de
      sentence and word lengths typical for German
  random_sentences.py --question-chance 0.2 --exclamation-chance 0.1
      20% questions, 10% exclamations, rest statements
  random_sentences.py --char-repetition-chance 0.05 --max-char-repetitions 30
      stretch characters, as in random_word.py
"""


def _probability(value: str) -> float:
    """Parse a probability in [0, 1]."""
    probability = float(value)
    if not 0.0 <= probability <= 1.0:
        msg = "must be between 0 and 1"
        raise argparse.ArgumentTypeError(msg)
    return probability


def _positive_int(value: str) -> int:
    """Parse a positive integer."""
    number = int(value)
    if number < 1:
        msg = "must be at least 1"
        raise argparse.ArgumentTypeError(msg)
    return number


def _parse_cmd_args() -> argparse.Namespace:
    """Parse the command line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Generate random, pronounceable sentences from random_word.py. "
            "Word and sentence lengths are sampled from simple language "
            "profiles."
        ),
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "words_per_sentence",
        nargs="?",
        default=None,
        type=_positive_int,
        help="fixed number of words per sentence (default: sampled)",
    )
    parser.add_argument(
        "--min-words",
        default=DEFAULT_MIN_WORDS,
        type=_positive_int,
        help=(
            "lower bound for the sampled words per sentence "
            f"(default: {DEFAULT_MIN_WORDS})"
        ),
    )
    parser.add_argument(
        "--max-words",
        default=DEFAULT_MAX_WORDS,
        type=_positive_int,
        help=(
            "upper bound for the sampled words per sentence "
            f"(default: {DEFAULT_MAX_WORDS})"
        ),
    )
    parser.add_argument(
        "--count",
        default=1,
        type=_positive_int,
        help="number of sentences to generate (default: 1)",
    )
    parser.add_argument(
        "--language",
        default="mix",
        choices=sorted(LANGUAGE_PROFILES.keys()),
        help="language profile for length statistics (default: mix)",
    )
    parser.add_argument(
        "--question-chance",
        default=0.05,
        type=_probability,
        help="probability (0 to 1) that a sentence ends with '?' (default: 0.05)",
    )
    parser.add_argument(
        "--exclamation-chance",
        default=0.05,
        type=_probability,
        help="probability (0 to 1) that a sentence ends with '!' (default: 0.05)",
    )
    parser.add_argument(
        "--char-repetition-chance",
        default=0.0,
        type=_chance_type,
        help="chance (0 to 1) that each character is repeated (default: 0.0)",
    )
    parser.add_argument(
        "--max-char-repetitions",
        default=1,
        type=_repetitions_type,
        help=(
            "maximum number of extra repetitions for a repeated character, "
            "chosen uniformly from 1 to N (default: 1)"
        ),
    )
    namespace = parser.parse_args()
    if namespace.min_words > namespace.max_words:
        parser.error("min-words must be <= max-words")
    if namespace.question_chance + namespace.exclamation_chance > 1.0:
        parser.error("question-chance + exclamation-chance must be <= 1")
    return namespace


def _sample_word_count(
    profile: dict[str, float],
    fixed_count: int | None,
    min_words: int,
    max_words: int,
) -> int:
    """Return a sentence word count, sampled when no fixed count is given."""
    if fixed_count is not None:
        return fixed_count
    sampled = round(random.gauss(profile["sentence_mean"], profile["sentence_sd"]))
    return min(max_words, max(min_words, sampled))


def _generate_sized_word(
    profile: dict[str, float],
    char_repetition_chance: float,
    max_char_repetitions: int,
) -> str:
    """Generate a word whose length follows the profile's word-length stats.

    Sample a target length in characters, estimate the matching multigraph
    count, then retry until the word has exactly the target length (the
    retry is skipped when character repetition deliberately stretches words).
    """
    target_chars = round(random.gauss(profile["word_mean"], profile["word_sd"]))
    target_chars = min(MAX_WORD_CHARS, max(MIN_WORD_CHARS, target_chars))
    multigraph_count = max(1, round((target_chars - CHARS_BASE) / CHARS_PER_MULTIGRAPH))
    tries = 1 if char_repetition_chance > 0 else MAX_LENGTH_TRIES
    # Cycle the multigraph count around the estimate: short targets are
    # often unreachable with the estimate alone (1 and 2 both give ~2.3).
    candidates = [
        random_word.generate_word(
            max(1, multigraph_count + (0, 1, -1, 2)[attempt % 4]),
            char_repetition_chance,
            max_char_repetitions,
        )
        for attempt in range(tries)
    ]
    return min(candidates, key=lambda word: abs(len(word) - target_chars))


def _sentence_punctuation(
    question_chance: float,
    exclamation_chance: float,
) -> str:
    """Pick sentence-ending punctuation based on configured probabilities."""
    roll = random.random()  # noqa: S311  # nosec B311
    if roll < question_chance:
        return "?"
    if roll < question_chance + exclamation_chance:
        return "!"
    return "."


def generate_sentence(  # noqa: PLR0913  # pylint: disable=too-many-arguments
    profile: dict[str, float],
    *,
    words_per_sentence: int | None = None,
    min_words: int = DEFAULT_MIN_WORDS,
    max_words: int = DEFAULT_MAX_WORDS,
    question_chance: float = 0.05,
    exclamation_chance: float = 0.05,
    char_repetition_chance: float = 0.0,
    max_char_repetitions: int = 1,
) -> str:
    """Generate one random sentence using the given language length profile."""
    word_count = _sample_word_count(profile, words_per_sentence, min_words, max_words)
    words = [
        _generate_sized_word(profile, char_repetition_chance, max_char_repetitions)
        for _ in range(word_count)
    ]
    words[0] = words[0].capitalize()
    punctuation = _sentence_punctuation(question_chance, exclamation_chance)
    return " ".join(words) + punctuation


def main() -> None:
    """Run the script's code."""
    namespace = _parse_cmd_args()
    profile = LANGUAGE_PROFILES[namespace.language]
    sentences = [
        generate_sentence(
            profile=profile,
            words_per_sentence=namespace.words_per_sentence,
            min_words=namespace.min_words,
            max_words=namespace.max_words,
            question_chance=namespace.question_chance,
            exclamation_chance=namespace.exclamation_chance,
            char_repetition_chance=namespace.char_repetition_chance,
            max_char_repetitions=namespace.max_char_repetitions,
        )
        for _ in range(namespace.count)
    ]
    print(" ".join(sentences))  # noqa: T201 - printing is this CLI's output


if __name__ == "__main__":
    with suppress(KeyboardInterrupt):
        main()
