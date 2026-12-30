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
            Decision(key=f"reason:{identifier}", approved=True),
        ]),
    }
    def configured_model(measurements):
        def ask(schema, instructions, payload):
            inputs[schema] = payload
            measurements.append({
                "stage": schema.__name__, "input_tokens": 100, "cached_input_tokens": 20,
                "output_tokens": 10, "reasoning_tokens": 3, "estimated_usd": .000262, "seconds": .1,
            })
            return outputs[schema]
        return ask

    monkeypatch.setattr(main, "configured_model", configured_model)
    monkeypatch.setattr(main, "configured_embeddings", lambda *_: None)
    def search(question, units, *_):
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
    top_answer = soup.select_one(".plain-answer")
    assert top_answer == soup.find()
    assert "The general rule is 12 months." in top_answer.get_text()
    assert not top_answer.select("blockquote, details")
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
