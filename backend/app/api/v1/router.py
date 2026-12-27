from fastapi import APIRouter

from app.modules.ai.router import ai_router, investigations_router, runbooks_router
from app.modules.analytics.router import dashboard_router, monitor_metrics_router
from app.modules.auth.router import router as auth_router
from app.modules.checks.router import router as checks_router
from app.modules.incidents.router import router as incidents_router
from app.modules.monitors.router import router as monitors_router
from app.modules.notifications.router import router as notifications_router
from app.modules.workspaces.router import router as workspaces_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(workspaces_router)
api_router.include_router(monitors_router)
api_router.include_router(checks_router)
api_router.include_router(monitor_metrics_router)
api_router.include_router(incidents_router)
api_router.include_router(investigations_router)
api_router.include_router(notifications_router)
api_router.include_router(dashboard_router)
api_router.include_router(runbooks_router)
api_router.include_router(ai_router)
