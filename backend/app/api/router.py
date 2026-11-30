from fastapi import APIRouter

from app.api.routes import actions, chat, documents, health, metrics

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(documents.router)
api_router.include_router(chat.router)
api_router.include_router(actions.router)
api_router.include_router(metrics.router)
