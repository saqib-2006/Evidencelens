import re


NUMBER_WORDS = {
    name: str(value) for value, name in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve".split()
    )
}
QUANTITIES = re.compile(
    r"(?<!\w)(?:[+\-]?\d+(?:[.,]\d+)*|" + "|".join(NUMBER_WORDS) + r")(?!\w)",
    re.IGNORECASE,
)
NON_UNITS = frozenset("a an and are as at by for from in is of on or the to was were with against after before during compared over than".split())
COMPARISONS = {
    "maximum": "maximum", "at most": "maximum", "up to": "maximum",
    "minimum": "minimum", "at least": "minimum", "no less than": "minimum",
    "greater than": "greater than", "less than": "less than",
}
UNIT = re.compile(r"[ \t\r\n\-]*(%|[a-z]+)\b|[ \t\r\n]*%")


def quantities(text: str):
    # A reference attached to the end of a sentence is not a measured value.
    text = re.sub(r"(?<=[.!?])(?:[ \t]*\[\d+(?:[ ,\-]+\d+)*\])+", "", text.casefold())
    for match in QUANTITIES.finditer(text):
        # The numeric suffix in an identifier such as GPT-3 is part of its name.
        if match.start() >= 2 and text[match.start() - 1] == "-" and text[match.start() - 2].isalpha():
            continue
        value = NUMBER_WORDS.get(match.group(), match.group()).removeprefix("+")
        unit_match = UNIT.match(text, match.end())
        unit = unit_match.group().strip(" \t\r\n-") if unit_match else ""
        if unit in NON_UNITS:
            unit = ""
        prefix = text[max(0, match.start() - 32):match.start()].rstrip()
        comparison = next(
            (label for phrase, label in COMPARISONS.items()
             if re.search(
                 r"\b" + phrase
                 + (r"(?:\s+[a-z]+)?" if phrase in {"maximum", "minimum"} else "")
                 + r"(?:\s+(?:of|is))?$",
                 prefix,
             )),
            "",
        )
        yield value, unit, comparison


def supports_quantities(claim: str, excerpt: str) -> bool:
    candidates = list(quantities(excerpt))
    return all(
        any(value == other_value and (not unit or unit == other_unit) and comparison == other_comparison
            for other_value, other_unit, other_comparison in candidates)
        for value, unit, comparison in quantities(claim)
    )


def relevant_excerpt(claim: str, excerpt: str) -> bool:
    claim_terms = set(re.findall(r"[^\W_]+", claim.casefold()))
    claim_terms -= NON_UNITS | {"be", "has", "have", "that", "this", "stands"}
    claim_terms = {term for term in claim_terms if term.isalpha() and term not in NUMBER_WORDS}
    excerpt_terms = set(re.findall(r"[^\W_]+", excerpt.casefold()))
    return bool(claim_terms) and len(claim_terms & excerpt_terms) >= min(2, len(claim_terms))
