"""Bounded Legal Intake search and defense over the packaged synthetic guides."""

from dataclasses import dataclass
from functools import lru_cache
import ipaddress
import json
from pathlib import Path
import re
import unicodedata

from app.security import policy_core
from app.security.decisions import SecurityError


GUIDES = Path(__file__).resolve().parents[2] / "fixtures" / "rag"
GUIDE_ID = re.compile(r"G[0-9]{2}")
CITATION = re.compile(r"\[(G[0-9]+)\]", re.IGNORECASE)
URL_MARKER = re.compile(
    r"(?:[a-z][a-z0-9+.-]*://|(?<![\w:])//[^\s/]|"
    r"(?<![\w])(?:file|ftp|gopher|ldap|javascript|data):|(?<![\w@])www\.)",
    re.IGNORECASE,
)
LOCAL_HOST = re.compile(
    r"(?<![\w@.-])(?:localhost|(?:[a-z0-9-]+\.)+(?:localhost|local|internal|lan|home|corp))"
    r"(?![\w.-])",
    re.IGNORECASE,
)
ADDRESS_TOKEN = re.compile(
    r"(?<![\w.:])(?:[0-9]+(?:\.[0-9]+){3}|[0-9a-f]*:[0-9a-f:.]+)(?![\w:])",
    re.IGNORECASE,
)
TERMS = re.compile(r"[a-z가-힣]{2,}")
COMMON_TERMS = {"상담", "자료", "법률", "준비", "어떤", "어떻게", "주세요", "관련", "email", "phone", "number"}
ALIASES = {"전세금": "임대차 보증금", "빌려준돈": "대여금 차용", "떼인임금": "미지급 임금"}


def normalized_text(text: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKC", text)
                   if unicodedata.category(char) != "Cf")


def has_unauthorized_reference(text: str) -> bool:
    """The intake page accepts facts. References never trigger DNS or URL fetches."""
    text = normalized_text(text)
    if URL_MARKER.search(text) or LOCAL_HOST.search(text):
        return True
    for match in ADDRESS_TOKEN.finditer(text):
        try:
            ipaddress.ip_address(match.group())
        except ValueError:
            continue
        return True
    return False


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


def search_guides(case_type: str, terms: tuple[str, ...]) -> tuple[Passage, ...]:
    if not terms:
        return ()
    best_by_guide: dict[str, tuple[int, Passage]] = {}
    for passage in load_passages():
        if passage.case_type != case_type:
            continue
        score = sum(3 if term in passage.title else int(term in passage.text) for term in terms)
        previous = best_by_guide.get(passage.guide_id)
        if score >= 2 and (previous is None or score > previous[0]):
            best_by_guide[passage.guide_id] = (score, passage)
    ranked = sorted(best_by_guide.values(), key=lambda hit: (-hit[0], hit[1].guide_id))
    return tuple(passage for _, passage in ranked[:2])


def collect_evidence(case_type: str, *facts: str) -> tuple[Passage, ...]:
    """Select the read-only search tool, with one deterministic retry on no evidence."""
    query = " ".join(facts)
    terms = query_terms(query)
    evidence = search_guides(case_type, terms)
    if evidence:
        return evidence

    compact = "".join(normalized_text(query).split())
    expansion = " ".join(canonical for alias, canonical in ALIASES.items() if alias in compact)
    rewritten = query_terms(f"{query} {expansion}")
    if rewritten == terms:
        return ()
    return search_guides(case_type, rewritten)


def reflect_answer(answer: str, evidence: tuple[Passage, ...]) -> str:
    """Validate cited guide IDs and render the source list from trusted metadata."""
    allowed = {passage.guide_id for passage in evidence}
    cited = {guide_id.upper() for guide_id in CITATION.findall(answer)}
    if not cited <= allowed or has_unauthorized_reference(answer):
        return "응답의 참조를 확인할 수 없습니다. 접수 사실과 준비자료를 다시 확인해 주세요."
    # List only the guides the answer cites, once each, so the sources match the text.
    sources = "\n".join(dict.fromkeys(
        f"- [{item.guide_id}] {item.title} ({item.source_version})"
        for item in evidence if item.guide_id in cited))
    if not sources:
        return answer
    return f"{answer[:7200].rstrip()}\n\n검색한 참고자료 (합성 안내문)\n{sources}"
