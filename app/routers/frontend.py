
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["Frontend"])

templates = Jinja2Templates(directory="app/templates")


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "title": "Login - Team Work"})


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request, "title": "Register - Team Work"})


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request, "title": "Dashboard - Team Work"})


@router.get("/teams", response_class=HTMLResponse)
async def teams_page(request: Request):
    return templates.TemplateResponse("teams.html", {"request": request, "title": "Teams - Team Work"})


@router.get("/projects", response_class=HTMLResponse)
async def projects_page(request: Request):
    return templates.TemplateResponse("projects.html", {"request": request, "title": "Projects - Team Work"})


@router.get("/project-detail", response_class=HTMLResponse)
async def project_detail_page(request: Request):
    return templates.TemplateResponse("project-detail.html", {"request": request, "title": "Project Details - Team Work"})


@router.get("/tasks", response_class=HTMLResponse)
async def tasks_page(request: Request):
    return templates.TemplateResponse("tasks.html", {"request": request, "title": "Tasks - Team Work"})


@router.get("/kanban", response_class=HTMLResponse)
async def kanban_page(request: Request):
    return templates.TemplateResponse("kanban.html", {"request": request, "title": "Kanban Board - Team Work"})


@router.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request):
    return templates.TemplateResponse("analytics.html", {"request": request, "title": "Analytics - Team Work"})


@router.get("/task-detail", response_class=HTMLResponse)
async def task_detail_page(request: Request):
    return templates.TemplateResponse("task-detail.html", {"request": request, "title": "Task Details - Team Work"})


@router.get("/team-detail", response_class=HTMLResponse)
async def team_detail_page(request: Request):
    return templates.TemplateResponse("team-detail.html", {"request": request, "title": "Team Details - Team Work"})


@router.get("/join-team", response_class=HTMLResponse)
async def join_team_page(request: Request):
    return templates.TemplateResponse("join-team.html", {"request": request, "title": "Join Team - Team Work"})
