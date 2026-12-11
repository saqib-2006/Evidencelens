"""Conservative recovery of directly stated facts from original PDF text."""
import re
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ExtractedFact:
    chunk_index: int
    quote: str
    answer: str


NUMBER = r"\d+(?:\.\d+)?%?"
SECTION_END = re.compile(r"(?:^|\n)\s*(?:1[. \t]*)?Introduction\b", re.IGNORECASE)
COMPETITOR = re.compile(r"\b(?:et\s+al|competitor|baseline|previous\s+work|whose)\b", re.IGNORECASE)
OWN_RESULT = re.compile(
    r"\b(?:we\s+(?:obtain|achieve|report|evaluate)|our\s+[^.!?]{0,90}?"
    r"\b(?:obtains?|achieves?|reports?)|(?:obtains?|achieves?|reports?))\b", re.IGNORECASE,
)
MODEL_NAME = r"[A-Z][A-Za-z0-9]*(?:[-â€“][A-Za-z0-9]+)+|[A-Z]{2,}[A-Za-z0-9]*"


ACRONYM_QUESTION = re.compile(
    r"what does ([a-z][a-z0-9]{1,9}) stand for(?: in (?:the|this) (?:pdf|document|report))?[?.]?",
    re.IGNORECASE,
)
DEFINITION_QUESTION = re.compile(
    r"(?:what is|define) ([a-z][a-z0-9 -]{0,74}?)(?: in (?:the|this) (?:pdf|document|report))?[?.]?",
    re.IGNORECASE,
)
DEFINITION_BODY = r"\s+(?:is\s+(?:a|an|the)|means|refers\s+to)\s+[^.!?]{4,360}[.!?]"


def extract_definition(question: str, chunks: Sequence[str]) -> ExtractedFact | None:
    query = " ".join(question.split())
    acronym_question = ACRONYM_QUESTION.fullmatch(query)
    definition = DEFINITION_QUESTION.fullmatch(query)
    if not (acronym_question or definition):
        return None

    term = (acronym_question or definition)[1]
    is_short = bool(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9]{1,9}", term))
    acronym = term.upper()
    explicit_patterns = []
    ordinary_patterns = []
    if is_short:
        # Each word must contribute the corresponding initial. Whitespace and
        # hyphens cover OCR line breaks and compounds such as retrieval-augmented.
        initials = r"[\s\-\u2010-\u2015]+".join(re.escape(letter) + r"[^\W\d_]*" for letter in acronym)
        parentheses = rf"(?P<expansion>{initials})\s*\(\s*{re.escape(acronym)}\s*\)"
        if acronym_question:
            explicit_patterns.append(rf"\b{parentheses}")
            explicit_patterns.append(
                rf"\b{re.escape(acronym)}\s+stands\s+for\s+(?P<expansion>{initials})\b(?=\s*(?:[.,;!?)]|$))"
            )
        else:
            explicit_patterns.append(rf"\b{parentheses}{DEFINITION_BODY}")
    if definition:
        literal = r"[\s\-\u2010-\u2015]+".join(map(re.escape, re.split(r"[\s-]+", term)))
        explicit_patterns.append(rf"\b{literal}\s*\([A-Z][A-Z0-9]{{1,9}}\){DEFINITION_BODY}")
        ordinary_patterns.append(rf"\b{literal}{DEFINITION_BODY}")

    for patterns in (explicit_patterns, ordinary_patterns):
        candidates = {}
        compiled = [re.compile(pattern, re.IGNORECASE) for pattern in patterns]
        for index, chunk in enumerate(chunks):
            for pattern in compiled:
                for match in pattern.finditer(chunk):
                    excerpt = match[0]
                    if acronym_question:
                        expansion = " ".join(match["expansion"].split())
                        answer = f"{acronym} stands for {expansion}."
                        key = re.sub(r"[\W_]+", " ", expansion.casefold()).strip()
                    else:
                        answer = " ".join(excerpt.split())
                        key = re.sub(r"\s*\([^)]*\)", "", answer).casefold()
                    candidates.setdefault(key, ExtractedFact(index, excerpt, answer))
        if candidates:
            return next(iter(candidates.values())) if len(candidates) == 1 else None
    return None


def extract_reported_fact(question: str, chunks: Sequence[str], pages: Sequence[int]) -> ExtractedFact | None:
    query = " ".join(question.casefold().split())
    abstract = bool(re.search(r"\babstract\b", query))
    depth = bool(re.search(r"\b(?:deepest|maximum depth|maximum number of layers)\b", query))
    generator = bool(re.match(r"which\b.*\bmodel\b.*\bgenerator\b", query))
    metric = re.match(
        r"what\s+([a-z0-9][a-z0-9 -]{1,28}?)\s+(?:did\s+(?:the\s+(?:paper|authors|study))\s+report|"
        r"(?:is|was)\s+reported)\b", query,
    )
    if not chunks or not (depth and abstract or generator or metric):
        return None

    first_page = [chunk for chunk, page in zip(chunks, pages, strict=True) if page == 1]
    title = next((line.strip() for chunk in first_page for line in chunk.splitlines() if line.strip()), "")
    scope_match = re.search(r"\bon\s+(?:the\s+)?(.+?)(?:\s+in the abstract|\s+according to|[?]|$)", query)
    scope = " ".join(scope_match[1].split()) if scope_match else None
    # A named system followed by a colon in the title can identify the paper's own model.
    title_model = re.match(r"([A-Za-z][A-Za-z0-9-]{1,24}):", title)
    candidates = {}
    after_abstract = False
    for index, (chunk, page) in enumerate(zip(chunks, pages, strict=True)):
        if abstract and (page != 1 or after_abstract):
            continue
        section_end = SECTION_END.search(chunk) if abstract else None
        text = chunk[:section_end.start()] if section_end else chunk
        after_abstract = section_end is not None
        if depth and abstract:
            match = re.search(
                r"\b(?:a\s+)?(?:maximum\s+depth\s+of|depth\s+of\s+up\s+to)"
                r"\s+(?P<value>\d+)\s+layers\b", text, re.IGNORECASE,
            )
            dataset = re.search(r"\bon\s+(?:the\s+)?([a-z][a-z0-9_-]+)", query)
            if match and (not dataset or re.search(rf"\b{re.escape(dataset[1])}\b", text[:match.start()], re.IGNORECASE)):
                prefix = text[:match.start()]
                boundaries = list(re.finditer(r"[.!?]\s+(?=[A-Z])", prefix))
                start = boundaries[-1].end() if boundaries else 0
                excerpt = text[start:match.end()].strip()
                candidates.setdefault(match["value"], ExtractedFact(index, excerpt, f"The reported maximum depth was {match['value']} layers."))
        elif generator:
            match = re.search(
                rf"(?i:\bgenerator\s*:\s*)[^!?]{{0,180}}?\b(?:We|we)\s+use\s+(?P<model>{MODEL_NAME})\b", text,
            )
            if match:
                candidates.setdefault(match["model"].casefold(), ExtractedFact(index, match[0], f"The generator uses {match['model']}."))
        elif metric:
            if scope:
                vicinity = " ".join(
                    chunks[j] for j in range(max(0, index - 1), min(index + 2, len(chunks)))
                    if pages[j] == page
                )
                if scope not in " ".join(vicinity.casefold().split()):
                    continue
            label = r"[\s-]+".join(map(re.escape, re.split(r"[\s-]+", metric[1])))
            for match in re.finditer(rf"\b{label}\b\s*(?:\s+of\s+|\s*[:=]\s*|\s+was\s+)(?P<value>{NUMBER})",
                                     text, re.IGNORECASE):
                # Keep ownership in the same sentence, including across line breaks.
                prefix = text[:match.start()]
                boundaries = list(re.finditer(r"[.!?]\s+(?=[A-Z])", prefix))
                start = boundaries[-1].end() if boundaries else 0
                context = prefix[start:]
                owner = OWN_RESULT.search(context)
                if not owner or COMPETITOR.search(context):
                    continue
                is_first_person = bool(re.match(r"we\s|our\s", owner[0], re.IGNORECASE))
                is_title_model = title_model and re.search(
                    rf"\b{re.escape(title_model[1])}\b", context[:owner.start()], re.IGNORECASE,
                )
                if not (is_first_person or is_title_model):
                    continue
                excerpt = text[start:match.end()].strip()
                candidates.setdefault(match["value"], ExtractedFact(index, excerpt, f"The reported {metric[1]} was {match['value']}."))
    return next(iter(candidates.values())) if len(candidates) == 1 else None
