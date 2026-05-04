"""fastapi-cms — динамический CMS для example.com
FastAPI + SQLite + Jinja2 + cookie auth
Запуск: uvicorn app:app --host 127.0.0.1 --port 8001
"""
import os
import secrets
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request, Form, UploadFile, File, Depends, HTTPException, Cookie, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import (Column, Integer, String, Text, DateTime, Boolean,
                        create_engine, func, ForeignKey)
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship
from passlib.hash import argon2

# ============== CONFIG ==============
BASE_DIR = Path(__file__).parent.resolve()
DB_PATH = BASE_DIR / "guide.db"
UPLOAD_DIR = BASE_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"
TEMPLATE_DIR = BASE_DIR / "templates"
UPLOAD_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "changeme-please")
SECRET_KEY = os.environ.get("SECRET_KEY", secrets.token_hex(32))
COOKIE_NAME = "guide_session"
SESSION_TTL_HOURS = 24

# ============== DB ==============
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()

class Page(Base):
    __tablename__ = "pages"
    id = Column(Integer, primary_key=True)
    slug = Column(String(200), unique=True, index=True, nullable=False)
    title = Column(String(300), nullable=False)
    content = Column(Text, default="")
    template = Column(String(50), default="page.html")  # page.html | raw.html
    is_homepage = Column(Boolean, default=False)
    is_published = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    seo_title = Column(String(300), default="")
    seo_description = Column(Text, default="")
    seo_keywords = Column(String(500), default="")
    og_image = Column(String(500), default="")
    tags = Column(String(500), default="")
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

class Image(Base):
    __tablename__ = "images"
    id = Column(Integer, primary_key=True)
    filename = Column(String(300), nullable=False)
    original_name = Column(String(300), default="")
    path = Column(String(500), nullable=False)
    size_bytes = Column(Integer, default=0)
    mime_type = Column(String(100), default="")
    uploaded_at = Column(DateTime, default=func.now())

class Setting(Base):
    __tablename__ = "settings"
    key = Column(String(100), primary_key=True)
    value = Column(Text, default="")

class SessionToken(Base):
    __tablename__ = "session_tokens"
    token = Column(String(64), primary_key=True)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=func.now())

Base.metadata.create_all(engine)

# Default settings (fill on first run)
def init_settings():
    db = SessionLocal()
    try:
        defaults = {
            "site_title": "My Site — FastAPI CMS",
            "site_description": "Lightweight FastAPI-based content management system",
            "favicon_url": "",
            "header_logo_text": "Your Name",
            "footer_copyright": "© 2026 · Your Name · Made with FastAPI",
            "contact_email": "you@example.com",
            "contact_telegram": "@your_telegram",
            "contact_github": "your_github_username",
        }
        for k, v in defaults.items():
            if not db.query(Setting).filter_by(key=k).first():
                db.add(Setting(key=k, value=v))
        db.commit()
    finally:
        db.close()

init_settings()

# ============== AUTH ==============
ADMIN_PASSWORD_HASH = argon2.hash(ADMIN_PASSWORD)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_session(db: Session) -> str:
    token = secrets.token_hex(32)
    expires = datetime.utcnow() + timedelta(hours=SESSION_TTL_HOURS)
    db.add(SessionToken(token=token, expires_at=expires))
    # Clean old
    db.query(SessionToken).filter(SessionToken.expires_at < datetime.utcnow()).delete()
    db.commit()
    return token

def require_auth(session: Optional[str] = Cookie(default=None, alias=COOKIE_NAME),
                 db: Session = Depends(get_db)):
    if not session:
        raise HTTPException(status_code=302, headers={"Location": "/admin/login"})
    tok = db.query(SessionToken).filter_by(token=session).first()
    if not tok or tok.expires_at < datetime.utcnow():
        raise HTTPException(status_code=302, headers={"Location": "/admin/login"})
    return True

# ============== APP ==============
app = FastAPI(title="fastapi-cms")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))

def settings_dict(db: Session) -> dict:
    return {s.key: s.value for s in db.query(Setting).all()}

# ============== PUBLIC ROUTES ==============
@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    page = db.query(Page).filter_by(is_homepage=True, is_published=True).first()
    if not page:
        page = db.query(Page).filter_by(slug="index", is_published=True).first()
    if not page:
        return HTMLResponse("<h1>Сайт настраивается</h1><p><a href='/admin/'>Перейти в админку</a></p>")
    return templates.TemplateResponse(page.template or "page.html", {
        "request": request, "page": page, "settings": settings_dict(db),
        "menu": db.query(Page).filter_by(is_published=True).order_by(Page.sort_order).all()
    })

@app.get("/page/{slug}", response_class=HTMLResponse)
def page_view(slug: str, request: Request, db: Session = Depends(get_db)):
    page = db.query(Page).filter_by(slug=slug, is_published=True).first()
    if not page:
        raise HTTPException(404, "Page not found")
    return templates.TemplateResponse(page.template or "page.html", {
        "request": request, "page": page, "settings": settings_dict(db),
        "menu": db.query(Page).filter_by(is_published=True).order_by(Page.sort_order).all()
    })

@app.get("/favicon.ico")
def favicon(db: Session = Depends(get_db)):
    s = db.query(Setting).filter_by(key="favicon_url").first()
    if s and s.value:
        return RedirectResponse(s.value)
    return RedirectResponse("/static/favicon.svg")

# ============== ADMIN ROUTES ==============
@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_get(request: Request):
    return templates.TemplateResponse("admin/login.html", {"request": request, "error": None})

@app.post("/admin/login")
def admin_login_post(request: Request, username: str = Form(), password: str = Form(),
                     db: Session = Depends(get_db)):
    if username == ADMIN_USER and argon2.verify(password, ADMIN_PASSWORD_HASH):
        token = create_session(db)
        resp = RedirectResponse("/admin/", status_code=303)
        resp.set_cookie(COOKIE_NAME, token, httponly=True, max_age=SESSION_TTL_HOURS * 3600,
                        samesite="lax", secure=False)
        return resp
    return templates.TemplateResponse("admin/login.html",
        {"request": request, "error": "Неверный логин или пароль"})

@app.get("/admin/logout")
def admin_logout(session: Optional[str] = Cookie(default=None, alias=COOKIE_NAME),
                 db: Session = Depends(get_db)):
    if session:
        db.query(SessionToken).filter_by(token=session).delete()
        db.commit()
    resp = RedirectResponse("/admin/login")
    resp.delete_cookie(COOKIE_NAME)
    return resp

@app.get("/admin/", response_class=HTMLResponse)
def admin_dashboard(request: Request, _=Depends(require_auth), db: Session = Depends(get_db)):
    return templates.TemplateResponse("admin/dashboard.html", {
        "request": request,
        "pages_count": db.query(Page).count(),
        "images_count": db.query(Image).count(),
        "settings": settings_dict(db)
    })

@app.get("/admin/pages", response_class=HTMLResponse)
def admin_pages(request: Request, _=Depends(require_auth), db: Session = Depends(get_db)):
    pages = db.query(Page).order_by(Page.sort_order, Page.id).all()
    return templates.TemplateResponse("admin/pages.html",
        {"request": request, "pages": pages})

@app.get("/admin/pages/new", response_class=HTMLResponse)
def admin_page_new(request: Request, _=Depends(require_auth)):
    return templates.TemplateResponse("admin/page-edit.html",
        {"request": request, "page": None})

@app.post("/admin/pages/new")
def admin_page_create(slug: str = Form(), title: str = Form(),
                      content: str = Form(""), template: str = Form("page.html"),
                      is_published: bool = Form(False), is_homepage: bool = Form(False),
                      sort_order: int = Form(0), seo_title: str = Form(""),
                      seo_description: str = Form(""), seo_keywords: str = Form(""),
                      og_image: str = Form(""), tags: str = Form(""),
                      _=Depends(require_auth), db: Session = Depends(get_db)):
    if is_homepage:
        db.query(Page).update({"is_homepage": False})
    p = Page(slug=slug, title=title, content=content, template=template,
             is_published=is_published, is_homepage=is_homepage, sort_order=sort_order,
             seo_title=seo_title, seo_description=seo_description, seo_keywords=seo_keywords,
             og_image=og_image, tags=tags)
    db.add(p); db.commit()
    return RedirectResponse("/admin/pages", status_code=303)

@app.get("/admin/pages/{page_id}", response_class=HTMLResponse)
def admin_page_edit_get(page_id: int, request: Request, _=Depends(require_auth),
                        db: Session = Depends(get_db)):
    page = db.query(Page).get(page_id)
    if not page: raise HTTPException(404)
    return templates.TemplateResponse("admin/page-edit.html",
        {"request": request, "page": page})

@app.post("/admin/pages/{page_id}")
def admin_page_update(page_id: int, slug: str = Form(), title: str = Form(),
                      content: str = Form(""), template: str = Form("page.html"),
                      is_published: bool = Form(False), is_homepage: bool = Form(False),
                      sort_order: int = Form(0), seo_title: str = Form(""),
                      seo_description: str = Form(""), seo_keywords: str = Form(""),
                      og_image: str = Form(""), tags: str = Form(""),
                      _=Depends(require_auth), db: Session = Depends(get_db)):
    page = db.query(Page).get(page_id)
    if not page: raise HTTPException(404)
    if is_homepage:
        db.query(Page).filter(Page.id != page_id).update({"is_homepage": False})
    page.slug, page.title, page.content = slug, title, content
    page.template, page.is_published, page.is_homepage = template, is_published, is_homepage
    page.sort_order, page.seo_title, page.seo_description = sort_order, seo_title, seo_description
    page.seo_keywords, page.og_image, page.tags = seo_keywords, og_image, tags
    db.commit()
    return RedirectResponse("/admin/pages", status_code=303)

@app.post("/admin/pages/{page_id}/delete")
def admin_page_delete(page_id: int, _=Depends(require_auth), db: Session = Depends(get_db)):
    page = db.query(Page).get(page_id)
    if page:
        db.delete(page); db.commit()
    return RedirectResponse("/admin/pages", status_code=303)

@app.get("/admin/images", response_class=HTMLResponse)
def admin_images(request: Request, _=Depends(require_auth), db: Session = Depends(get_db)):
    images = db.query(Image).order_by(Image.uploaded_at.desc()).all()
    return templates.TemplateResponse("admin/images.html",
        {"request": request, "images": images})

@app.post("/admin/images/upload")
async def admin_image_upload(file: UploadFile = File(...), _=Depends(require_auth),
                             db: Session = Depends(get_db)):
    today = datetime.utcnow().strftime("%Y/%m")
    target_dir = UPLOAD_DIR / today
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = secrets.token_hex(8) + "_" + Path(file.filename or "image").name
    target_path = target_dir / safe_name
    with target_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    rel_path = f"/uploads/{today}/{safe_name}"
    img = Image(filename=safe_name, original_name=file.filename or "",
                path=rel_path, size_bytes=target_path.stat().st_size,
                mime_type=file.content_type or "")
    db.add(img); db.commit()
    return RedirectResponse("/admin/images", status_code=303)

@app.post("/admin/images/{image_id}/delete")
def admin_image_delete(image_id: int, _=Depends(require_auth), db: Session = Depends(get_db)):
    img = db.query(Image).get(image_id)
    if img:
        try:
            (UPLOAD_DIR.parent / img.path.lstrip("/")).unlink(missing_ok=True)
        except Exception: pass
        db.delete(img); db.commit()
    return RedirectResponse("/admin/images", status_code=303)

@app.get("/admin/settings", response_class=HTMLResponse)
def admin_settings_get(request: Request, _=Depends(require_auth), db: Session = Depends(get_db)):
    return templates.TemplateResponse("admin/settings.html",
        {"request": request, "settings": settings_dict(db)})

@app.post("/admin/settings")
async def admin_settings_post(request: Request, _=Depends(require_auth),
                              db: Session = Depends(get_db)):
    form = await request.form()
    for key, value in form.items():
        s = db.query(Setting).filter_by(key=key).first()
        if s:
            s.value = str(value)
        else:
            db.add(Setting(key=key, value=str(value)))
    db.commit()
    return RedirectResponse("/admin/settings", status_code=303)

@app.post("/admin/favicon/upload")
async def admin_favicon_upload(file: UploadFile = File(...), _=Depends(require_auth),
                               db: Session = Depends(get_db)):
    target = STATIC_DIR / "favicon.svg"
    if not file.filename or not file.filename.lower().endswith(('.svg', '.ico', '.png')):
        raise HTTPException(400, "Только SVG/ICO/PNG")
    with target.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    s = db.query(Setting).filter_by(key="favicon_url").first()
    if s:
        s.value = "/static/favicon.svg"
    else:
        db.add(Setting(key="favicon_url", value="/static/favicon.svg"))
    db.commit()
    return RedirectResponse("/admin/settings", status_code=303)

# ============== HEALTH ==============
@app.get("/health")
def health():
    return {"status": "ok", "ts": datetime.utcnow().isoformat()}
