import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable

LETTERS = str.maketrans("ąćęłńóśźż", "acelnoszz")
ENDINGS = re.compile(
    r"(?:iego|iemu|ymi|imi|ego|emu|ach|ami|ych|ich|iej|iem|owi|om|ow|ej|em|ym|im|[aeiouy])$"
)
LONGEST = 7
SHORTEST = 3
SHORTEST_CORE = 4
COMMON = 0.12
FEWEST = 15
CATEGORY = 4
CATEGORIES_PER_WORD = 4
LOWEST_SHARE = 0.04
PRIOR = 3


def stem(word: str) -> str:
    word = word.lower().translate(LETTERS)
    short = word
    for _ in range(2):
        core = ENDINGS.sub("", short)
        if len(core) < SHORTEST_CORE:
            break
        short = core
    short = short[:LONGEST]
    while len(short) > SHORTEST and short[-1] in "aeiouy":
        short = short[:-1]
    return short if len(short) >= SHORTEST else word


def stems(text: str) -> set[str]:
    return {stem(word) for word in re.findall(r"[^\W\d_]{3,}", text)}


def learn_words(tenders: Iterable[tuple[str, str]]) -> dict[str, list]:
    seen, categories = Counter(), Counter()
    together: dict[str, Counter] = defaultdict(Counter)
    total = 0
    for text, cpv in tenders:
        category = cpv[:CATEGORY]
        total += 1
        categories[category] += 1
        for word in stems(text):
            seen[word] += 1
            together[word][category] += 1
    words = {}
    for word, count in seen.items():
        if count < FEWEST:
            continue
        if count > COMMON * total:
            words[word] = [0, {}]
            continue
        lifts = {
            category: (hits + PRIOR * categories[category] / total) / (count + PRIOR)
            for category, hits in together[word].items()
            if hits / count > 2 * categories[category] / total
        }
        best = sorted(lifts.items(), key=lambda item: -item[1])[:CATEGORIES_PER_WORD]
        words[word] = [
            round(math.log(total / count), 2),
            {category: round(share, 2) for category, share in best if share >= LOWEST_SHARE},
        ]
    return words
