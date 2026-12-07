"""Unit tests for the framework-free core (run: pytest)."""
from pathlib import Path

import pytest

from app.core.citations import verify_citations
from app.core.ingest import IngestError, extract_pages
from app.core.rag import RagPipeline
from app.core.store import DocumentStore

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"


@pytest.fixture()
def store(tmp_path):
    return DocumentStore(tmp_path / "docs.json", SAMPLE)


class FakeLLM:
    def __init__(self, reply): self.reply, self.calls = reply, 0
    def chat(self, messages, **kw): self.calls += 1; return self.reply


def test_citation_valid():
    c = verify_citations("Tested every delivery [1]. Calibrated weekly [2][3].", 3)
    assert c.ok and c.cited == [1, 2, 3] and not c.invalid


def test_citation_hallucinated_number_is_flagged():
    c = verify_citations("Payments on the 7th [4].", 3)
    assert not c.ok and c.invalid == [4]


def test_missing_citation_fails():
    assert not verify_citations("Payments are on the 7th.", 3).ok


def test_refusal_detected():
    c = verify_citations("NOT_IN_DOCUMENTS: The documents do not cover this.", 3)
    assert c.declined and c.ok


def test_versions_tagged(store):
    status = {d.name: d.status for d in store.docs}
    assert status["Circular_Payment_2025-04-01.txt"] == "current"
    assert status["Circular_Payment_2024-03-01.txt"] == "superseded"
    assert status["Redhill_Bylaws.txt"] == "only"


def test_current_question_prefers_latest_circular(store):
    top = store.index.search("When are payments made to members?", 1)[0].chunk
    assert top.doc_name == "Circular_Payment_2025-04-01.txt"


def test_historical_question_prefers_old_circular(store):
    top = store.index.search("What was the payment day last year?", 1)[0].chunk
    assert top.doc_name == "Circular_Payment_2024-03-01.txt"


def test_fat_testing_retrieves_bylaw_section(store):
    top = store.index.search("How often is milk fat tested at the collection centre?", 1)[0].chunk
    assert top.doc_name == "Redhill_Bylaws.txt" and top.section.startswith("Section 4.2")


def test_chunks_carry_metadata(store):
    assert all(c.doc_name and c.page >= 1 for c in store.index.chunks)


def test_pipeline_verifies_and_returns_sources(store):
    res = RagPipeline(store, FakeLLM("Fat is tested at every delivery [1].")).answer("How often is milk fat tested?")
    assert res.check.ok and res.sources[0]["page"] >= 1


def test_pipeline_flags_invalid_citation(store):
    res = RagPipeline(store, FakeLLM("Fat is tested daily [9].")).answer("How often is milk fat tested?")
    assert res.check.invalid == [9] and not res.check.ok


def test_unrelated_question_declines_without_llm_call(store):
    llm = FakeLLM("x")
    res = RagPipeline(store, llm).answer("zzzz qqqq")
    assert res.check.declined and llm.calls == 0


def test_unsupported_file_rejected():
    with pytest.raises(IngestError):
        extract_pages("a.docx", b"x")


def test_add_and_remove_document(store):
    doc = store.add_file("note.txt", b"Section 1 Test\nOxen are not accepted at the collection centre premises.")
    assert any(d["name"] == "note.txt" for d in store.summary())
    assert store.remove(doc.id)

def test_alt_citation_formats_are_normalised():
    c = verify_citations("Fat is tested at every delivery [Source 1]. Weekly [1, 2] and (Source 3).", 3)
    assert c.ok and c.cited == [1, 2, 3] and "Source" not in c.normalized


def test_bold_or_paraphrased_refusal_is_detected():
    assert verify_citations("**NOT_IN_DOCUMENTS**: not covered.", 3).declined
    assert verify_citations("The documents do not mention exporting milk powder.", 3).declined


def test_year_in_parentheses_is_not_a_citation():
    c = verify_citations("Effective from (2025) [1].", 1)
    assert c.ok and not c.invalid