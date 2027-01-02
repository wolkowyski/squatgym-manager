"""SquatGym Manager: FastAPI application.

The API lives under /api. In production the same app serves the built React frontend,
so the whole system is deployed as a single service.
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import DataError, DBAPIError

from .config import get_settings
from .db import SessionLocal
from .routers import (auth, checkins, classes, communication, gym, machines, management, members, payments, plans,
                      portal, reports, staff, stock, users)
from .services.notifications import sync_alerts

log = logging.getLogger('squatgym')


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        with SessionLocal() as db:
            created = sync_alerts(db)
            log.info('Automatic alerts created at startup: %s', created)
    except Exception:  # the database may not be migrated yet; alerts are synced again on demand
        log.exception('Could not sync alerts at startup')
    yield


settings = get_settings()
app = FastAPI(title='SquatGym Manager', version='1.4.0', lifespan=lifespan,
              description='Sistema de gestión integral para SquatGym (ERS TPI ADS 2025). API REST.')
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=['*'], allow_headers=['*'],
                   allow_credentials=True)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# What PostgreSQL answers when the data of a request does not fit, by SQLSTATE. The routers check the usual cases
# and explain them better; this covers the rest and the requests that arrive at the same time.
DATABASE_ERRORS = {
    '23505': (409, 'Ya existe un registro con esos datos'),
    '23503': (422, 'Uno de los datos elegidos no existe'),
    '23502': (422, 'Falta un dato obligatorio'),
    '22001': (422, 'Uno de los textos es demasiado largo'),
    '22003': (422, 'Uno de los números es demasiado grande'),
}


@app.exception_handler(DBAPIError)
def database_error(_: Request, error: DBAPIError):
    code = getattr(error.orig, 'sqlstate', None) or ''
    if code in DATABASE_ERRORS:
        status, detail = DATABASE_ERRORS[code]
    elif isinstance(error, DataError):
        status, detail = 422, 'Uno de los datos no es válido'
    else:
        log.error('Database error', exc_info=error)
        status, detail = 503, 'No se pudo usar la base de datos. Probá de nuevo en un momento'
    return JSONResponse({'detail': detail}, status)


for module in (gym, auth, users, members, payments, portal, checkins, classes, plans, staff, stock, management,
               machines, communication, reports):
    app.include_router(module.router, prefix='/api')


@app.get('/api/health', tags=['sistema'])
def health():
    with SessionLocal() as db:
        db.execute(text('select 1'))
    return {'status': 'ok', 'demo': settings.demo_mode}


# ---- built frontend (single page app) ---------------------------------------
dist = (Path(__file__).resolve().parent.parent / settings.frontend_dist).resolve()
if (dist / 'index.html').exists():
    app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')

    @app.get('/{path:path}', include_in_schema=False)
    def spa(path: str):
        if path.startswith('api/'):
            raise HTTPException(404, 'No existe esa dirección de la API')
        file = (dist / path).resolve()
        if path and file.is_file() and dist in file.parents:
            return FileResponse(file)
        return FileResponse(dist / 'index.html')
