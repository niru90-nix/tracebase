"""FastAPI entry point for the local Tracebase workspace."""
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .auth import identify
from .config import ADMIN, DEMO_USERS, MAX_BYTES, ROOT, VIEWER, settings
from .database import Session, database, initialize
from .routes import auth_routes, chat_routes, code_routes
from .services.ai_agent import ModelError
from .services.code_parser import SourceError


@asynccontextmanager
async def lifespan(_):
    settings.validate()
    initialize()
    with Session() as db:
        auth_routes.seed_users(db)
        code_routes.seed_samples(db)
    yield


app = FastAPI(title="Tracebase", lifespan=lifespan, docs_url=None, redoc_url=None,
              openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")
app.include_router(auth_routes.router)
app.include_router(code_routes.router)
app.include_router(chat_routes.router)
if settings.demo:
    app.add_middleware(TrustedHostMiddleware,
                       allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def security(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if (request.headers.get("X-Tracebase") != "1" or
                (origin and urlsplit(origin).netloc != request.headers.get("host"))):
            return JSONResponse({"detail": "Invalid request origin or missing X-Tracebase header."}, 403)
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BYTES + 16384:
            return JSONResponse({"detail": "Request too large. Maximum source file size is 512 KiB."}, 413)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse({"detail": "Check the required fields, formats and length limits."}, 422)


@app.exception_handler(SourceError)
async def invalid_source(request, exc):
    return JSONResponse({"detail": str(exc)}, 422)


@app.exception_handler(ModelError)
async def model_error(request, exc):
    return JSONResponse({"detail": str(exc)}, exc.status)


@app.exception_handler(Exception)
async def unexpected(request, exc):
    return JSONResponse({"detail": "The operation failed. Check local server logs."}, 500)


@app.get("/login")
def login_page(request: Request, db=Depends(database)):
    if identify(request, db):
        return RedirectResponse("/", 303)
    return templates.TemplateResponse(request=request, name="login.html",
                                      context={"accounts": DEMO_USERS if settings.demo else ()})


@app.get("/")
def workspace(request: Request, db=Depends(database)):
    user = identify(request, db)
    if not user:
        return RedirectResponse("/login", 303)
    return templates.TemplateResponse(request=request, name="index.html", context={
        "user": user, "admin": user.role == ADMIN, "viewer": user.role == VIEWER,
        "provider": settings.provider, "local_repo": bool(settings.repo)})
