from fastapi import APIRouter

from app.api.open_api import admin_router as open_api_admin_router
from app.api.v1 import auth, brand, catalog, datasources, datasets, indicators, open_clients, organizations, roles, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(roles.router)
api_router.include_router(users.router)
api_router.include_router(brand.public_router)
api_router.include_router(brand.admin_router)
api_router.include_router(datasources.router)
api_router.include_router(catalog.router)
api_router.include_router(indicators.router)
api_router.include_router(datasets.router)
api_router.include_router(open_api_admin_router)
api_router.include_router(open_clients.router)
