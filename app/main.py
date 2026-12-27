"""Web application entry point."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from openai import OpenAIError
from pydantic import BaseModel, Field

from app.legislation import load_corpus
from app.model import ModelUnavailable, configured_model
from app.workflow import answer_question


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


APP_DIRECTORY = Path(__file__).resolve().parent

app = FastAPI(title="Queensland Rental Law Assistant")
app.mount("/static", StaticFiles(directory=APP_DIRECTORY / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIRECTORY / "templates")


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/answer")
def submit_question(request: Request, form: Question):
    question = form.question.strip()
    if not question:
        raise HTTPException(422, "Enter a rental law question.")
    try:
        result = answer_question(question, load_corpus(), configured_model())
    except ModelUnavailable as error:
        raise HTTPException(503, str(error)) from error
    except (OSError, ValueError, OpenAIError) as error:
        raise HTTPException(503, "A complete, validated response could not be produced.") from error
    return templates.TemplateResponse(
        request=request, name="answer.html", context={"result": result},
    )
