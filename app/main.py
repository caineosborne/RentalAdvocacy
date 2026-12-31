"""Web application entry point."""

from pathlib import Path
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from openai import OpenAIError

from app.legislative_tools import LegislativeLookup, ToolLimits
from app.legislation import load_corpus
from app.references import load_reference_index
from app.model import ModelUnavailable, configured_embeddings, configured_model
from app.query_normalisation import normalise_question
from app.retrieval import EMBEDDING_MODEL, DIMENSIONS, RetrievalSettings, hybrid_search, retrieval_units
from app.tenancy import Question
from app.workflow import answer_question


APP_DIRECTORY = Path(__file__).resolve().parent

app = FastAPI(title="Queensland Rental Law Assistant")
app.mount("/static", StaticFiles(directory=APP_DIRECTORY / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIRECTORY / "templates")


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/qa")
def qa_home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={"qa": True})


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/answer")
def submit_question(request: Request, form: Question):
    return render_question(request, form, qa=False)


@app.post("/qa/answer")
def submit_qa_question(request: Request, form: Question):
    return render_question(request, form, qa=True)


def render_question(request: Request, form: Question, *, qa):
    question = form.question.strip()
    if not question:
        raise HTTPException(422, "Enter a rental law question.")
    start = perf_counter()
    try:
        measurements = []
        ask = configured_model(measurements)
        settings = RetrievalSettings.from_environment()
        embed = configured_embeddings(EMBEDDING_MODEL, DIMENSIONS, measurements) if settings.method == "hybrid" else None
        case_details = form.case_details()
        search_question = form.search_query(case_details)
        corpus = load_corpus()
        units = retrieval_units(corpus)
        normalisation = normalise_question(question, measurements, enabled=settings.normalise_query)
        rewritten = (form.search_query(case_details, question=normalisation["query"])
                     if normalisation["status"] == "used" else None)
        ranking = {} if qa else None
        candidates = hybrid_search(search_question, units, embed, settings, normalised_query=rewritten, trace=ranking)
        reference_index = load_reference_index(corpus)
        tool_limits = ToolLimits.from_environment()

        lookup = LegislativeLookup(search_question, units, reference_index, tool_limits)

        trace = {"search_query": search_question, "retrieval_method": settings.method,
                 "case_details": case_details, "normalisation": normalisation, "search_ranking": ranking} if qa else None
        result = answer_question(question, candidates, ask, case_details=case_details, lookup=lookup, trace=trace)
        result["candidates"] = list(candidates.values())
        result["measurements"] = measurements
        result["elapsed_seconds"] = round(perf_counter() - start, 3)
        result["form_conflicts"] = case_details["form_conflicts"]
    except ModelUnavailable as error:
        raise HTTPException(503, str(error)) from error
    except (OSError, ValueError, OpenAIError) as error:
        raise HTTPException(503, "A complete, validated response could not be produced.") from error
    return templates.TemplateResponse(
        request=request, name="qa_answer.html" if qa else "answer.html",
        context={"result": result, "trace": trace},
        headers={"Cache-Control": "no-store"} if qa else None,
    )
