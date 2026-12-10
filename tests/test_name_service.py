"""Conservative spelling suggestions for the configured laboratory test names."""

import re
from difflib import SequenceMatcher


class TestNameService:
    """Match long aliases approximately; never guess short abbreviations."""

    # Question words are not test names. Other words must not silently select
    # the previous test from conversation memory.
    QUESTION_WORDS = set("""what is are was were my the a an of for in on to and or
        please show tell give me about result results value values level levels
        range ranges reference normal threshold thresholds upper lower limit
        limits bound bounds cutoff cutoffs within above below high low does do
        it that this mean means explain why more further previous test tests
        report use switch select load change entire whole summary all overall
        how much have i can you elaborate with at blood serum instead not
        yes no than equal including compare comparison its them those these
        definition description define meaning fasting count function panel
        repeat say again their they s""".split())

    def __init__(self, catalog):
        self.catalog = catalog

    def resolve(self, message):
        """Return rewritten text, spelling suggestions, and unknown words.

        Approximate matches require >= 0.82 similarity and a 0.08 lead over
        the next distinct test. Ambiguous or weak matches remain unresolved.
        """
        rewritten = message
        remaining = re.sub(r"\blab[-_ ]?\d+\b", " ", message.lower())
        aliases = sorted(
            ((alias.lower(), name) for name, items in self.catalog.items()
             for alias in set(items + [name])),
            key=lambda item: len(item[0]), reverse=True,
        )
        for alias, name in aliases:
            remaining = re.sub(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", " ", remaining)

        # Possessives in follow-ups ("that test's value") are not new names.
        remaining = re.sub(r"(?<=\w)['?]s\b", "", remaining)
        words = re.findall(r"[a-z0-9]+", remaining)
        suggestions = []
        unknown = []
        index = 0
        while index < len(words):
            word = words[index]
            if word in self.QUESTION_WORDS:
                index += 1
                continue
            found = False
            # Try multiword aliases before a single misspelled word.
            for size in range(min(4, len(words) - index), 0, -1):
                tokens = words[index:index + size]
                phrase = " ".join(tokens)
                if len(phrase) < 4:
                    continue
                scores = {}
                for alias, name in aliases:
                    if len(alias) < 4 or len(alias.split()) != size:
                        continue
                    score = SequenceMatcher(None, phrase, alias).ratio()
                    scores[name] = max(scores.get(name, 0), score)
                ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
                if ranked and ranked[0][1] >= 0.82 and (len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= 0.08):
                    name = ranked[0][0]
                    pattern = r"\b" + r"\s+".join(map(re.escape, tokens)) + r"\b"
                    rewritten = re.sub(pattern, name, rewritten, flags=re.IGNORECASE)
                    suggestions.append(name)
                    index += size
                    found = True
                    break
            if not found:
                unknown.append(word)
                index += 1
        return rewritten, list(dict.fromkeys(suggestions)), unknown
