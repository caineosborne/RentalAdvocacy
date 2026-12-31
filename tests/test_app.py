import json

import pytest

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_homepage():
    response = client.get("/")

    assert response.status_code == 200
    assert "Queensland Rental Law Assistant" in response.text
    fields = BeautifulSoup(response.text, "html.parser").select("#question-form [name]")
    assert [field["name"] for field in fields] == [
        "question", "accommodation_type", "agreement_type", "agreement_signed", "agreement_start", "agreement_end", "event_date",
    ]
    assert all("required" not in field.attrs for field in fields[1:])


def test_question_route_renders_validated_result(monkeypatch):
    from app import main
    from app.workflow import Decision, Interpretation, Review, Row, Selection, SelectionItem, Span

    identifier = "act-2008-073:sec.93"
    inputs = {}
    outputs = {
        Selection: Selection(provisions=[
            SelectionItem(provision_id=identifier, reason="Timing of rent increases")
        ]),
        Interpretation: Interpretation(outcome="answered", rows=[
            Row(kind="answer", statement="The general rule is 12 months. <script>example</script>", evidence=[
                Span(provision_id=identifier, first_line=1, last_line=1)
            ]),
            Row(kind="guidance", statement="Ask the agent when the rent last went up.", evidence=[
                Span(provision_id=identifier, first_line=1, last_line=1)
            ]),
            Row(kind="practical_tip", statement="notices", evidence=[]),
            Row(kind="form_fact", statement="You entered a periodic agreement.", evidence=[]),
            Row(kind="assumption", statement="I’m assuming the lessor is not exempt.", evidence=[]),
            Row(kind="missing", statement="The last rent increase date could change the answer.", evidence=[]),
            Row(kind="interpretation", statement="The minimum period runs from the last increase.", evidence=[
                Span(provision_id=identifier, first_line=1, last_line=1)
            ]),
        ]),
        Review: Review(outcome="answered", decisions=[
            Decision(key="row:0", approved=True),
            Decision(key="row:1", approved=True),
            Decision(key="row:2", approved=True),
            Decision(key="row:3", approved=True),
            Decision(key="row:4", approved=True),
            Decision(key="row:5", approved=True),
            Decision(key="row:6", approved=True),
            Decision(key=f"reason:{identifier}", approved=True),
        ]),
    }
    def configured_model(measurements):
        def ask(schema, instructions, payload, *, retrieval_stage=None):
            inputs[schema] = payload
            measurements.append({
                "stage": schema.__name__, "input_tokens": 100, "cached_input_tokens": 20,
                "output_tokens": 10, "reasoning_tokens": 3, "estimated_usd": .000262, "seconds": .1,
            })
            return outputs[schema]
        return ask

    monkeypatch.setattr(main, "configured_model", configured_model)
    monkeypatch.setattr(main, "configured_embeddings", lambda *_: None)
    monkeypatch.setenv("RENTAL_NORMALISE_QUERY", "0")
    def search(question, units, *_, **kwargs):
        assert "Agreement type: periodic agreement" in question
        return {identifier: units[identifier]}

    monkeypatch.setattr(main, "hybrid_search", search)
    response = client.post("/answer", json={
        "question": "When can the rent increase?",
        "agreement_type": "periodic",
        "agreement_start": "2025-11-02",
        "event_date": "2026-10-07",
    })

    assert response.status_code == 200
    html = response.text
    assert html.index("What should I do?") < html.index("What does the law say?")
    assert html.index("What does the law say?") < html.index("Facts and assumptions")
    assert html.index("Facts and assumptions") < html.index("Retrieved legislation")
    assert html.index("Retrieved legislation") < html.index("Retrieval candidates (1)")
    soup = BeautifulSoup(html, "html.parser")
    usage = soup.select_one(".review-usage")
    assert usage == soup.find()
    assert " ".join(usage.summary.get_text().split()) == (
        "300 input tokens · 30 output tokens · Est. US$0.00078600"
    )
    assert "open" not in usage.attrs
    assert [row.th.get_text(strip=True) for row in usage.select("tbody tr")] == [
        "Selection", "Interpretation", "Review",
    ]
    top_answer = soup.select_one(".plain-answer")
    assert top_answer == usage.find_next_sibling()
    assert "The general rule is 12 months." in top_answer.get_text()
    assert not top_answer.select("blockquote, details")
    assert "Optional practical tips" not in top_answer.get_text()
    guidance, tip = top_answer.select("ul.claims > li")
    assert "Ask the agent" in guidance.get_text()
    assert guidance.select_one(".inline-citation")
    assert "keeping a copy of the notice" in tip.get_text()
    assert not tip.select(".inline-citation")
    citation = top_answer.select_one(".inline-citation")
    assert citation.get_text(strip=True) == "Act s 93(1)"
    target = soup.find(id=citation["href"].removeprefix("#"))
    assert target is not None
    assert target.select_one(".source-lines")
    assert "Initial RAG retrieval" in target.get_text()
    assert "open" in soup.select_one(".retrieved-legislation").attrs
    candidate_details = next(el for el in soup.select("details") if el.summary.get_text(strip=True).startswith("Retrieval candidates"))
    assert "open" not in candidate_details.attrs
    assert "You entered a periodic agreement." in html
    assert "Other assumptions" in html and "Details that could change the answer" in html

    supplied = {
        "agreement_type": "periodic agreement",
        "agreement_start": "2025-11-02", "event_date": "2026-10-07",
    }
    for stage in (Interpretation, Review):
        context = json.loads(inputs[stage])
        assert context["case_details"]["user_supplied"] == supplied
        assert "agreement_type" not in context["case_details"]["defaults"]
        assert "event_date" not in context["case_details"]["defaults"]
        assert context["queensland_today"]
    assert "periodic agreement" in inputs[Selection]
    assert "Minimum period before rent can be increased" in html
    assert "#sec.93" in html
    assert "less than 12 months after the last rent increase" in html
    assert "&lt;script&gt;" in html
    assert "Cached input" in html and "Reasoning" in html
    assert "0.00078600" in html


@pytest.mark.parametrize("keep_cited_guidance", [True, False])
def test_fire_guidance_appears_before_rental_steps(keep_cited_guidance):
    from app.legislation import load_corpus
    from app.main import templates
    from app.workflow import Interpretation, Row, Span, validate_evidence

    identifier = "act-2008-073:sec.217"
    provision = load_corpus()[identifier]
    rows = validate_evidence(Interpretation(outcome="partial", rows=[
        Row(kind="limitation", statement="I can’t confirm when the house will be fit to live in.", evidence=[]),
        Row(kind="guidance", statement="Notify the relevant emergency repair contact.", evidence=[
            Span(provision_id=identifier, first_line=3, last_line=9)
        ]),
        Row(kind="safety_action", statement="Arbitrary model text.", evidence=[]),
        Row(kind="safety_action", statement="active_house_fire", evidence=[]),
    ]), {identifier: provision})
    assert set(rows) == {"row:0", "row:1", "row:3"}
    if not keep_cited_guidance:
        del rows["row:1"]
    html = templates.get_template("answer.html").render(result={
        "outcome": "partial", "rows": list(rows.values()), "sections": [provision], "candidates": [],
    })
    assert html.index("Get out of the house") < html.index("Triple Zero (000)")
    assert html.index("Triple Zero (000)") < html.index("Once you’re safe")
    follow_up = (
        "Notify the relevant emergency repair contact." if keep_cited_guidance
        else "You can also let your agent know what happened."
    )
    assert html.index("Once you’re safe") < html.index(follow_up) < html.index("What does the law say?")
    assert "Queensland Fire Department" in html
    assert "Arbitrary model text" not in html


def test_model_access_disabled_by_default(monkeypatch):
    monkeypatch.setenv("RENTAL_ENABLE_MODEL", "0")
    response = client.post("/answer", json={"question": "When can my rent increase?"})
    assert response.status_code == 503
    assert "disabled" in response.json()["detail"]


@pytest.mark.parametrize("normalisation", ["disabled", "used", "fallback"])
def test_qa_view_traces_stage_retrieval_and_review(monkeypatch, normalisation):
    from app import main
    from app import query_normalisation
    from types import SimpleNamespace
    from app.workflow import Decision, Interpretation, Review, Row, Selection, SelectionItem, Span

    rule, mandatory, draft_extra, review_extra = (f"act-2008-073:sec.{section}" for section in (193, 192, 194, 195))
    schemas = []

    def ask(schema, instructions, payload, *, retrieval_stage=None):
        schemas.append(schema)
        if schema is Selection:
            assert "When can the agent enter? <script>" in payload
            assert "Unannounced entry notice" not in payload
            return Selection(provisions=[SelectionItem(provision_id=rule, reason="Entry notice")])
        if schema is Interpretation:
            assert json.loads(payload)["question"] == "When can the agent enter? <script>"
            retrieval_stage.invoke("get_references", {"provision_id": mandatory, "direction": "reverse"})
            retrieval_stage.invoke("get_provision", {"provision_id": draft_extra})
            return Interpretation(outcome="answered", rows=[
                Row(kind="answer", statement="Check the entry notice.", evidence=[
                    Span(provision_id=rule, first_line=1, last_line=1),
                ]),
                Row(kind="condition", statement="Draft with an unread citation.", evidence=[
                    Span(provision_id=review_extra, first_line=1, last_line=1),
                ]),
                Row(kind="guidance", statement="Draft that review rejects.", evidence=[
                    Span(provision_id=draft_extra, first_line=1, last_line=1),
                ]),
            ])
        retrieval_stage.invoke("get_provision", {"provision_id": review_extra})
        return Review(outcome="answered", decisions=[
            Decision(key="row:0", approved=True), Decision(key="row:2", approved=False),
        ])

    monkeypatch.setenv("RENTAL_RETRIEVAL_METHOD", "keyword")
    monkeypatch.setenv("RENTAL_NORMALISE_QUERY", "0" if normalisation == "disabled" else "1")
    monkeypatch.setattr(main, "configured_model", lambda _: ask)

    nano_questions = []

    def create(**kwargs):
        nano_questions.append(kwargs["input"])
        assert kwargs["model"] == "gpt-5.4-nano"
        assert kwargs["store"] is False
        return SimpleNamespace(status="completed" if normalisation == "used" else "incomplete",
                               output_text="Unannounced entry notice <script>", usage=SimpleNamespace(
                                   input_tokens=250, output_tokens=40, input_tokens_details=None, output_tokens_details=None,
                               ))

    monkeypatch.setattr(query_normalisation, "configured_client", lambda: SimpleNamespace(
        responses=SimpleNamespace(create=create),
    ))

    def search(query, units, *_, normalised_query, trace):
        assert query == "When can the agent enter? <script>"
        if normalisation == "used":
            assert normalised_query == "Unannounced entry notice <script>"
        else:
            assert normalised_query is None
        trace.update(original_ids=[rule], normalised_ids=[rule] if normalised_query else [])
        return {rule: units[rule]}

    monkeypatch.setattr(main, "hybrid_search", search)
    link = BeautifulSoup(client.get("/").text, "html.parser").select_one('a[target="_blank"]')
    assert link["href"].endswith("/qa")
    qa_page = BeautifulSoup(client.get("/qa").text, "html.parser")
    assert qa_page.select_one("#question-form")["data-endpoint"] == "/qa/answer"

    response = client.post("/qa/answer", json={"question": "When can the agent enter? <script>"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "&lt;script&gt;" in response.text
    assert schemas == [Selection, Interpretation, Review]
    soup = BeautifulSoup(response.text, "html.parser")
    inputs, rag, selection, drafting, checks, review, answer, sources = soup.select("details.qa-stage")
    assert "When can the agent enter?" in inputs.get_text()
    assert nano_questions == ([] if normalisation == "disabled" else ["When can the agent enter? <script>"])
    if normalisation == "used":
        assert "Unannounced entry notice &lt;script&gt;" in response.text
        assert "0.00010000" in inputs.get_text()
        assert "Normalised query ranking" in rag.get_text()
    elif normalisation == "fallback":
        assert "Search used the original query" in inputs.get_text()
    assert "1 candidate" in rag.summary.get_text()
    assert "2 sent to drafting" in selection.summary.get_text()
    assert f"From {rule}" in selection.get_text()
    assert selection.select_one(".source-lines")
    assert "2 to start + 1 added = 3 available" in drafting.summary.get_text()
    assert len(soup.select(".qa-stage-description")) == 7
    assert "get_references" in drafting.get_text()
    assert drafting.find("a", href=f"#provision-{draft_extra}")
    assert "Draft with an unread citation." in checks.get_text()
    assert "Failed checks" in checks.get_text()
    assert review.find("a", href=f"#provision-{review_extra}")
    assert "Not approved" in review.get_text()
    assert "Check the entry notice." in answer.get_text()
    assert "Draft that review rejects." not in answer.get_text()
    assert sources.find(id=f"provision-{review_extra}").select_one(".source-lines")

    corpus = main.load_corpus()
    for stage, ids in (
        (rag, [rule]),
        (selection, [rule, mandatory]),
        (drafting, [rule, mandatory, draft_extra]),
        (checks, [rule, draft_extra]),
        (review, [rule, mandatory, draft_extra, review_extra]),
        (answer, [rule]),
        (sources, [rule, mandatory, draft_extra, review_extra]),
    ):
        headings = [f"{corpus[key]['label']} {corpus[key]['heading']}".strip() for key in ids]
        assert stage.select_one(".qa-copy textarea").get_text().splitlines() == headings
    assert inputs.select_one(".qa-copy-button") is None

    schemas.clear()
    monkeypatch.setattr(main, "hybrid_search", lambda *_, **__: {})
    empty = client.post("/qa/answer", json={"question": "When can the agent enter?"})
    assert empty.status_code == 200
    assert "Selection was skipped" in empty.text
    assert "qa-copy-button" not in empty.text
    assert not schemas


def test_nano_api_failure_falls_back_without_logging_the_error(monkeypatch):
    from openai import OpenAIError
    from app import query_normalisation

    def unavailable():
        raise OpenAIError("Private provider error detail")

    monkeypatch.setattr(query_normalisation, "configured_client", unavailable)
    measurements = []
    result = query_normalisation.normalise_question("My agent wants to do a walk-through tomorrow", measurements, enabled=True)
    assert result["status"] == "fallback" and result["query"] is None
    assert result["usage"] == measurements[0]
    assert measurements[0]["estimated_usd"] is None
    assert "Private provider error detail" not in str(result)


@pytest.mark.parametrize("model_name,effort", [
    ("gpt-6.2-sol", "low"),
    ("gpt-6.1-terra", "low"),
    ("gpt-6-luna", "low"),
    ("another-structured-output-model", None),
])
def test_openai_adapter_sends_configured_model(monkeypatch, model_name, effort):
    from types import SimpleNamespace

    from app import model
    from app.workflow import Selection

    captured = {}

    def parse(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="completed", output_parsed=Selection(provisions=[]))

    monkeypatch.setenv("RENTAL_ENABLE_MODEL", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", model_name)
    monkeypatch.setattr(model, "OpenAI", lambda **_: SimpleNamespace(
        responses=SimpleNamespace(parse=parse),
    ))

    ask = model.configured_model()
    assert ask(Selection, "Select provisions.", "Synthetic question.").provisions == []
    assert captured["model"] == model_name
    assert captured.get("reasoning", {}).get("effort") == effort
    assert captured["truncation"] == "disabled"



def test_optional_defaults_are_not_user_facts():
    from app.main import Question

    context = Question(question="My apartment is hot.").case_details()

    assert context["user_supplied"] == {}
    assert context["defaults"]["accommodation_type"] == "general residential tenancy"
    assert "agreement_type" not in context["defaults"]
    assert context["unknown_on_form"]["agreement_type"] == "not supplied on the form"
    assert context["defaults"]["event_date"].startswith("current or prospective")
    assert context["unknown_on_form"]["agreement_start"] == "not supplied on the form"
    assert "agreement_start" not in context["defaults"]
