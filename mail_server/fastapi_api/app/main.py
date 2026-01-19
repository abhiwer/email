import asyncpg
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import load_config
from app.db import run_migrations
from app.features.auth.router import router as auth_router
from app.features.labels.router import router as labels_router
from app.features.mail.router import router as mail_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    pool = await asyncpg.create_pool(dsn=config.database_url, min_size=1, max_size=10)
    async with pool.acquire() as conn:
        await run_migrations(conn)
    app.state.config = config
    app.state.db_pool = pool
    try:
        yield
    finally:
        await pool.close()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.options("/{full_path:path}")
async def cors_preflight(_: str) -> Response:
    return Response(status_code=204)


@app.exception_handler(HTTPException)
async def http_exception_handler(_, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.get("/health")
async def health_check() -> str:
    return "OK"


app.include_router(auth_router)
app.include_router(mail_router)
app.include_router(labels_router)


if __name__ == "__main__":
    import uvicorn

    config = load_config()
    uvicorn.run("app.main:app", host="0.0.0.0", port=config.web_api_port, reload=False)
