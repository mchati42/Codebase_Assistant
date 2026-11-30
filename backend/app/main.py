from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.about import router as about
from app.api.routes.repositories import router as repositories_router
app = FastAPI()

app.include_router(health_router)
app.include_router(about)
app.include_router(repositories_router)