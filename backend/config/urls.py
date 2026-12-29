from django.conf import settings
from django.contrib import admin
from django.urls import path
from ninja import NinjaAPI

from apps.accounts.api import router as accounts_router
from apps.catalog.api import router as catalog_router
from apps.core.api import router as core_router

api = NinjaAPI(
    title="santoahorro.ar API",
    version="0.1.0",
    docs_url="/docs" if settings.ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if settings.ENABLE_API_DOCS else None,
)
api.add_router("", core_router)
api.add_router("", accounts_router)
api.add_router("", catalog_router)

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/", api.urls),
]
