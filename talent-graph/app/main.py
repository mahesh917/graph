"""
TalentGraph — FastAPI app. Routes are intentionally thin: they call a
query function from queries.py and hand the result to a template. All
graph access goes through Database.run_read / run_write in db.py, so a
CognoDB outage is handled in one place (see `db_error` below).
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import queries
from .config import settings
from .db import db, DatabaseUnavailable


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        db.verify_connectivity()
        print("Connected to CognoDB.")
    except DatabaseUnavailable as exc:
        # Don't crash on startup — let the UI show a friendly error instead,
        # since a free-tier instance can be asleep/unreachable transiently.
        print(f"Warning: could not verify CognoDB connection at startup: {exc}")
    yield
    db.close()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def render_db_error(request: Request, exc: DatabaseUnavailable, status_code: int = 503):
    return templates.TemplateResponse(
        "error.html",
        {"request": request, "app_name": settings.app_name, "detail": str(exc)},
        status_code=status_code,
    )


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    try:
        stats = queries.get_stats(db)
    except DatabaseUnavailable as exc:
        return render_db_error(request, exc)
    return templates.TemplateResponse(
        "index.html", {"request": request, "app_name": settings.app_name, "stats": stats}
    )


@app.get("/people", response_class=HTMLResponse)
def people_list(request: Request, q: str = ""):
    try:
        people = queries.search_people(db, q)
    except DatabaseUnavailable as exc:
        return render_db_error(request, exc)
    return templates.TemplateResponse(
        "people_list.html",
        {"request": request, "app_name": settings.app_name, "people": people, "q": q},
    )


@app.get("/people/{person_id}", response_class=HTMLResponse)
def person_detail(request: Request, person_id: str):
    try:
        person = queries.get_person(db, person_id)
        if person is None:
            return templates.TemplateResponse(
                "error.html",
                {"request": request, "app_name": settings.app_name,
                 "detail": "That person doesn't exist (or was removed)."},
                status_code=404,
            )
        skills = queries.get_person_skills(db, person_id)
        projects = queries.get_person_projects(db, person_id)
        collaborators = queries.get_direct_collaborators(db, person_id)
    except DatabaseUnavailable as exc:
        return render_db_error(request, exc)
    return templates.TemplateResponse(
        "person_detail.html",
        {
            "request": request, "app_name": settings.app_name, "person": person,
            "skills": skills, "projects": projects, "collaborators": collaborators,
        },
    )


@app.get("/experts", response_class=HTMLResponse)
def expert_finder(request: Request, skill: str = ""):
    try:
        all_skills = queries.list_skills(db)
        results = queries.find_experts(db, skill) if skill else []
    except DatabaseUnavailable as exc:
        return render_db_error(request, exc)
    return templates.TemplateResponse(
        "expert_finder.html",
        {
            "request": request, "app_name": settings.app_name,
            "all_skills": all_skills, "selected_skill": skill, "results": results,
        },
    )


@app.get("/connect", response_class=HTMLResponse)
def connect(request: Request, person_a: str = "", person_b: str = ""):
    try:
        people = queries.search_people(db, "")
        path = None
        if person_a and person_b:
            if person_a == person_b:
                path = {"error": "Pick two different people."}
            else:
                path = queries.shortest_path_between(db, person_a, person_b)
                if path is None:
                    path = {"error": "No connection found within 8 hops."}
    except DatabaseUnavailable as exc:
        return render_db_error(request, exc)
    return templates.TemplateResponse(
        "connect.html",
        {
            "request": request, "app_name": settings.app_name, "people": people,
            "person_a": person_a, "person_b": person_b, "path": path,
        },
    )


@app.get("/projects/{project_id}", response_class=HTMLResponse)
def project_detail(request: Request, project_id: str):
    try:
        project = queries.get_project(db, project_id)
        if project is None:
            return templates.TemplateResponse(
                "error.html",
                {"request": request, "app_name": settings.app_name,
                 "detail": "That project doesn't exist."},
                status_code=404,
            )
        team = queries.get_project_team(db, project_id)
        required_skills = queries.get_project_required_skills(db, project_id)
        gaps = queries.skill_gap_for_project(db, project_id)
    except DatabaseUnavailable as exc:
        return render_db_error(request, exc)
    return templates.TemplateResponse(
        "project_detail.html",
        {
            "request": request, "app_name": settings.app_name, "project": project,
            "team": team, "required_skills": required_skills, "gaps": gaps,
        },
    )


@app.get("/mentors", response_class=HTMLResponse)
def mentors(request: Request, person_id: str = "", skill: str = ""):
    try:
        people = queries.search_people(db, "")
        all_skills = queries.list_skills(db)
        results = queries.recommend_mentors(db, person_id, skill) if (person_id and skill) else []
    except DatabaseUnavailable as exc:
        return render_db_error(request, exc)
    return templates.TemplateResponse(
        "mentors.html",
        {
            "request": request, "app_name": settings.app_name, "people": people,
            "all_skills": all_skills, "person_id": person_id, "skill": skill, "results": results,
        },
    )
