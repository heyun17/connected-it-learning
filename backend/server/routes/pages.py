from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def learning_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="learning.html",
        context={"initial_term_id": 1},
    )


@router.get("/learn/{term_id}", response_class=HTMLResponse)
def learning_page_with_term(request: Request, term_id: int):
    return templates.TemplateResponse(
        request=request,
        name="learning.html",
        context={"initial_term_id": term_id},
    )
