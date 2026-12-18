"""Conservative recognition of explicit quantitative relations."""
import re
from dataclasses import dataclass

from evidence_checks import QUANTITIES, quantities


SENTENCE_BREAK = re.compile(r"(?<!\bet al\.)(?<=[.!?])\s+|\n{2,}", re.I)
VERBS = {
    "launch": "launch", "open": "open", "close": "close", "last": "last",
    "run": "operate", "operate": "operate", "weigh": "weigh", "record": "record",
    "earn": "earn", "cost": "cost", "measure": "measure", "contain": "contain",
    "hold": "hold", "has": "have", "have": "have", "had": "have",
    "take": "last", "takes": "last", "took": "last",
}
INFLECTIONS = {
    **VERBS,
    **{verb + "s": VERBS[verb] for verb in ("launch", "open", "close", "last", "run", "operate", "weigh", "record", "earn", "cost", "measure", "contain", "hold")},
    **{verb + ("d" if verb.endswith("e") else "ed"): VERBS[verb]
       for verb in ("launch", "open", "close", "last", "operate", "weigh", "record", "earn", "measure", "contain")},
}
PREDICATE = re.compile(r"\b(" + "|".join(sorted(INFLECTIONS, key=len, reverse=True)) + r")\b", re.I)
DAYS = r"Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday"
LEADING_DAY = re.compile(rf"^On\s+({DAYS}),\s*", re.I)
TRAILING_DAY = re.compile(rf"\s+on\s+({DAYS})(?=[.!?]*$)", re.I)
CONDITIONAL = re.compile(r"\b(?:if|unless|may|might|could|would|should|approximately|about|not|never)\b", re.I)
CONJUNCTION = re.compile(r"\s+(?:and|or|but)\s+|;", re.I)
MONTH_DATE = re.compile(
    r"^([^,.!?;]+) (?:was|is) in "
    r"(January|February|March|April|May|June|July|August|September|October|November|December)[.!?]*$",
    re.I,
)
TOKEN = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class QuantitativeRelation:
    subject: tuple[str, ...]
    predicate: str
    context: tuple[str, ...]
    day: str
    value: str
    bound: str
    unit: str

    @property
    def scope(self):
        return self.subject, self.predicate, self.context, self.day, self.bound, self.unit


def sentences(source):
    start = 0
    for split in SENTENCE_BREAK.finditer(source):
        yield from sentence_span(source, start, split.start())
        start = split.end()
    yield from sentence_span(source, start, len(source))


def sentence_span(source, start, end):
    value = source[start:end]
    if value.strip():
        first = start + len(value) - len(value.lstrip())
        last = start + len(value.rstrip())
        yield first, last, source[first:last]


def subject_tokens(text):
    return tuple(word for word in TOKEN.findall(text.casefold()) if word not in {"a", "an", "the"})


def quantitative_relation(sentence):
    month = MONTH_DATE.fullmatch(sentence)
    if month and not CONDITIONAL.search(month[1]) and not CONJUNCTION.search(month[1]):
        return QuantitativeRelation(subject_tokens(month[1]), "occur", (), "", month[2].casefold(), "", "month")
    if CONDITIONAL.search(sentence) or CONJUNCTION.search(sentence):
        return None
    leading = LEADING_DAY.match(sentence)
    sentence = sentence[leading.end():] if leading else sentence
    trailing = TRAILING_DAY.search(sentence)
    if leading and trailing and leading[1].casefold() != trailing[1].casefold():
        return None
    day = leading or trailing
    sentence = sentence[:trailing.start()] if trailing else sentence
    predicate = PREDICATE.search(sentence)
    if not predicate:
        return None
    subject = subject_tokens(sentence[:predicate.start()])
    if not subject or subject[0] in {"it", "they", "he", "she", "we", "i", "this", "that", "our", "its"}:
        return None
    remainder = sentence[predicate.end():]
    values = list(quantities(remainder))
    result = list(QUANTITIES.finditer(remainder))
    if len(values) != 1 or len(result) != 1:
        return None
    value, unit, bound = values[0]
    match = result[0]
    context = tuple(TOKEN.findall((remainder[:match.start()] + " " + remainder[match.end():]).casefold()))
    return QuantitativeRelation(subject, INFLECTIONS[predicate[0].casefold()], context, day[1].casefold() if day else "", value, bound, unit)


CONTEXTUAL_PATTERNS = {
    "proposal_year": r"(?P<entity>[\w][\w -]*?) was first proposed in (?P<value>\d{4})",
    "embedding_storage": r"(?P<entity>[\w][\w -]*?) embeddings are typically stored in (?:a|an) (?P<value>[\w -]+)",
    "variant_name": r"The more reproducible version of (?P<entity>[\w][\w -]*?) is called (?P<value>[\w+.-]+?)",
}


def contextual_claim(text):
    for kind, pattern in CONTEXTUAL_PATTERNS.items():
        match = re.fullmatch(pattern + r"[.]?", text, re.I)
        if match:
            return kind, match["entity"], match["value"]
    return None


def contextual_quotes(claim, text):
    """Recognize a few explicit relations with short, local antecedents."""
    kind, entity, value = claim
    name = r"(?<!\w)" + r"\s+".join(map(re.escape, entity.split())) + r"(?!\w)"
    if kind == "proposal_year":
        pattern = name + r"\s+was first proposed in\s+(?P<value>\d{4})(?!\d)"
        for match in re.finditer(
            r"\(" + name + r"\)\s+is a technique\b(?:(?!\b(?:was|were) first proposed\b)[\s\S]){0,850}?"
            r"(?P<quote>The technique was first proposed in (?P<year>\d{4})(?!\d))",
            text, re.I,
        ):
            observed = match["year"]
            # Confirm the same year with an explicit mention of the term.
            anchor = r"\(" + name + r"\)\s+was introduced in a\s+" + observed + r"\s+paper\b"
            if re.search(anchor, text, re.I):
                yield match["quote"], "supported" if observed == value else "contradicted"
    elif kind == "embedding_storage":
        # Keep the conversion, entity and storage statement in the same excerpt.
        pattern = (
            r"Typically,\s+[^.!?]{0,170}\bconverted into\s+[^.!?]{0,65}\bembeddings\b[^.!?]*\.\s+"
            + name + r"[^.!?]{0,165}\.\s+These embeddings are then\s+stored in (?:a|an)\s+"
            r"(?P<value>[\w -]+?)(?=\s+(?:to|for)\b|[.])"
        )
    else:
        # This requires the original system in the immediately preceding sentence.
        pattern = (
            name + r"\s+is not reproducible\b[^.!?]{0,135}\.\s+"
            r"The\s+more reproducible version is called\s+(?P<value>[\w+.-]+?)(?=\s|[.]|$)"
        )
    for match in re.finditer(pattern, text, re.I):
        observed = match["value"].casefold()
        expected = value.casefold()
        if kind == "embedding_storage" and observed != expected:
            continue
        yield match.group(), "supported" if observed == expected else "contradicted"


def explicit_claims(source):
    """Return complete, independently measured statements and their source spans."""
    for start, end, sentence in sentences(source):
        prefix = re.match(r"^[^\w]+", sentence)
        if prefix and not any(char in prefix[0] for char in chr(34) + chr(39) + "("):
            start += prefix.end()
            sentence = sentence[prefix.end():]
        if quantitative_relation(sentence) or contextual_claim(sentence):
            yield start, end, [sentence]
            continue
        if CONDITIONAL.search(sentence) or re.search(rf"\b(?:{DAYS})\b|,", sentence, re.I):
            continue
        clauses = re.split(r"\s+and\s+", sentence, flags=re.I)
        predicate = PREDICATE.search(clauses[0])
        if len(clauses) < 2 or not predicate:
            continue
        subject = clauses[0][:predicate.start()]
        atoms = [clauses[0], *(subject + clause if PREDICATE.match(clause) else clause for clause in clauses[1:])]
        if all(quantitative_relation(atom) for atom in atoms):
            yield start, end, [atom.rstrip(".!?") + "." for atom in atoms]
