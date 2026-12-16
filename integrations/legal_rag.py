"""Bounded Legal Intake search and defense over the packaged synthetic guides."""

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re

from app.security import policy_core
from app.security.decisions import SecurityError
from app.security.reference_policy import has_unauthorized_reference, normalized_text


GUIDES = Path(__file__).resolve().parents[2] / "fixtures" / "rag"
GUIDE_ID = re.compile(r"G[0-9]{2}")
CITATION = re.compile(r"\[(G[0-9]+)\]", re.IGNORECASE)
TERMS = re.compile(r"[a-z가-힣]{2,}")
COMMON_TERMS = {"상담", "자료", "법률", "준비", "어떤", "어떻게", "주세요", "관련", "email", "phone", "number"}


@dataclass(frozen=True)
class Passage:
    guide_id: str
    case_type: str
    title: str
    source_version: str
    text: str

    def prompt_value(self) -> dict[str, str]:
        return {"documentId": self.guide_id, "title": self.title,
                "sourceVersion": self.source_version, "excerpt": self.text}


@lru_cache(maxsize=1)
def load_passages() -> tuple[Passage, ...]:
    """Open only the immutable, synthetic files listed in the packaged manifest."""
    passages = []
    seen = set()
    try:
        manifest = json.loads((GUIDES / "guides.json").read_text(encoding="utf-8"))
        for item in manifest:
            guide_id = item["documentId"]
            if not GUIDE_ID.fullmatch(guide_id) or guide_id in seen:
                raise ValueError("invalid synthetic guide identifier")
            seen.add(guide_id)
            title = safe_excerpt(item["title"])
            if not title:
                continue
            text = (GUIDES / "guides" / f"{guide_id}.md").read_text(encoding="utf-8")
            for paragraph in text.split("\n\n"):
                paragraph = paragraph.strip()
                if paragraph.startswith("#") or paragraph == "합성 학습 자료, 법률 자문 아님":
                    continue
                excerpt = safe_excerpt(paragraph)
                if excerpt:
                    passages.append(Passage(
                        guide_id, item["caseType"], title, item["sourceVersion"], excerpt,
                    ))
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise SecurityError("RETRIEVAL_UNAVAILABLE") from error
    if not passages:
        raise SecurityError("RETRIEVAL_UNAVAILABLE")
    return tuple(passages)


def safe_excerpt(text: str) -> str:
    if not text or has_unauthorized_reference(text):
        return ""
    decision = policy_core.check_input_policy(text, profile="retrieved")
    if decision.decision == policy_core.Decision.BLOCK:
        return ""
    masked = policy_core.mask_personal_data(text).safe_text
    return (masked if masked is not None else text)[:480]


def query_terms(text: str) -> tuple[str, ...]:
    terms = []
    for term in TERMS.findall(normalized_text(text).casefold()):
        if len(term) > 2 and term[-1] in "은는을를이가에와과도":
            term = term[:-1]
        if term not in COMMON_TERMS and term not in terms:
            terms.append(term)
    return tuple(terms[:12])


@dataclass(frozen=True)
class Concept:
    concept_id: str
    label: str
    case_type: str
    cues: tuple[str, ...]
    documented_by: tuple[str, ...]


@lru_cache(maxsize=1)
def load_ontology() -> tuple[Concept, ...]:
    """Load the small synthetic ontology and check every relation against the guide manifest."""
    try:
        data = json.loads((GUIDES / "ontology.json").read_text(encoding="utf-8"))
        guide_types = {passage.guide_id: passage.case_type for passage in load_passages()}
        concepts = []
        for item in data["concepts"]:
            concept = Concept(item["id"], item["label"], item["caseType"],
                              tuple(compact(cue) for cue in item["cues"]), tuple(item["documentedBy"]))
            if not concept.cues or not concept.documented_by or any(
                    guide_types.get(guide_id) != concept.case_type for guide_id in concept.documented_by):
                raise ValueError("ontology relation does not match the guide manifest")
            concepts.append(concept)
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise SecurityError("RETRIEVAL_UNAVAILABLE") from error
    return tuple(concepts)


def compact(text: str) -> str:
    return "".join(normalized_text(text).casefold().split())


def match_concepts(case_type: str, query: str) -> tuple[Concept, ...]:
    """Map the facts to concepts of the same case type. Concepts of other case types never match."""
    text = compact(query)
    return tuple(concept for concept in load_ontology()
                 if concept.case_type == case_type and any(cue in text for cue in concept.cues))


def search_guides(case_type: str, terms: tuple[str, ...],
                  allowed: frozenset[str] | None = None, minimum: int = 2) -> tuple[Passage, ...]:
    if not terms and minimum > 0:
        return ()
    best_by_guide: dict[str, tuple[int, Passage]] = {}
    for passage in load_passages():
        if passage.case_type != case_type or (allowed is not None and passage.guide_id not in allowed):
            continue
        score = sum(3 if term in passage.title else int(term in passage.text) for term in terms)
        previous = best_by_guide.get(passage.guide_id)
        if score >= minimum and (previous is None or score > previous[0]):
            best_by_guide[passage.guide_id] = (score, passage)
    ranked = sorted(best_by_guide.values(), key=lambda hit: (-hit[0], hit[1].guide_id))
    return tuple(passage for _, passage in ranked[:2])


def collect_evidence(case_type: str, *facts: str) -> tuple[Passage, ...]:
    """Search the read-only guides, then retry once through the ontology when nothing matched.

    1. Keyword search, limited to guides of the concepts the facts mention, when any match.
       This drops guides that only share common words with the facts.
    2. One rewrite: the matched concepts' labels are added to the query and their guides
       are read even when the wording differs ("전세금" -> 임대차 보증금 -> G02).
    """
    query = " ".join(facts)
    terms = query_terms(query)
    concepts = match_concepts(case_type, query)
    allowed = frozenset(g for concept in concepts for g in concept.documented_by) if concepts else None
    evidence = search_guides(case_type, terms, allowed)
    if evidence or not concepts:
        return evidence
    rewritten = query_terms(" ".join([query, *(concept.label for concept in concepts)]))
    return search_guides(case_type, rewritten, allowed, minimum=0)


def reflect_answer(answer: str, evidence: tuple[Passage, ...]) -> str | None:
    """Validate cited guide IDs and render the source list from trusted metadata.

    Returns None when the answer cites a guide that was not retrieved or carries a reference,
    so the caller can block it with a reason code and record a risk event.
    """
    allowed = {passage.guide_id for passage in evidence}
    cited = {guide_id.upper() for guide_id in CITATION.findall(answer)}
    if not cited <= allowed or has_unauthorized_reference(answer):
        return None
    # List only the guides the answer cites, once each, so the sources match the text.
    sources = "\n".join(dict.fromkeys(
        f"- [{item.guide_id}] {item.title} ({item.source_version})"
        for item in evidence if item.guide_id in cited))
    if not sources:
        return answer
    return f"{answer[:7200].rstrip()}\n\n검색한 참고자료 (합성 안내문)\n{sources}"
