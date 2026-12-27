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


def test_question_route_renders_validated_result(monkeypatch):
    from app import main
    from app.workflow import Decision, Interpretation, Review, Row, Selection, SelectionItem, Span

    identifier = "act-2008-073:sec.93"
    outputs = {
        Selection: Selection(provisions=[
            SelectionItem(provision_id=identifier, reason="Timing of rent increases")
        ]),
        Interpretation: Interpretation(outcome="answered", rows=[
            Row(kind="answer", statement="The general rule is 12 months. <script>example</script>", evidence=[
                Span(provision_id=identifier, first_line=1, last_line=1)
            ]),
        ]),
        Review: Review(outcome="answered", decisions=[
            Decision(key="row:0", approved=True),
            Decision(key=f"reason:{identifier}", approved=True),
        ]),
    }
    def configured_model(measurements):
        def ask(schema, *_):
            measurements.append({
                "stage": schema.__name__, "input_tokens": 100, "cached_input_tokens": 20,
                "output_tokens": 10, "reasoning_tokens": 3, "estimated_usd": .000262, "seconds": .1,
            })
            return outputs[schema]
        return ask

    monkeypatch.setattr(main, "configured_model", configured_model)
    monkeypatch.setattr(main, "configured_embeddings", lambda *_: None)
    monkeypatch.setattr(main, "hybrid_search", lambda question, units, *_: {identifier: units[identifier]})

    response = client.post("/answer", json={"question": "When can the rent increase?"})

    assert response.status_code == 200
    html = response.text
    assert html.index("Retrieval candidates (1)") < html.index("Retrieved legislation")
    assert html.index("Retrieved legislation") < html.index("Interpretation and assumptions")
    assert html.index("Interpretation and assumptions") < html.index("Answer and user guidance")
    assert "Minimum period before rent can be increased" in html
    assert "#sec.93" in html
    assert "less than 12 months after the last rent increase" in html
    assert "&lt;script&gt;" in html
    assert "Cached input" in html and "Reasoning" in html
    assert "0.00078600" in html


def test_model_access_disabled_by_default(monkeypatch):
    monkeypatch.setenv("RENTAL_ENABLE_MODEL", "0")
    response = client.post("/answer", json={"question": "When can my rent increase?"})
    assert response.status_code == 503
    assert "disabled" in response.json()["detail"]


def test_openai_adapter_sends_configured_model(monkeypatch):
    from types import SimpleNamespace

    from app import model
    from app.workflow import Selection

    captured = {}

    def parse(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="completed", output_parsed=Selection(provisions=[]))

    monkeypatch.setenv("RENTAL_ENABLE_MODEL", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-6.2-sol")
    monkeypatch.setattr(model, "OpenAI", lambda **_: SimpleNamespace(
        responses=SimpleNamespace(parse=parse),
    ))

    ask = model.configured_model()
    assert ask(Selection, "Select provisions.", "Synthetic question.").provisions == []
    assert captured["model"] == "gpt-6.2-sol"
