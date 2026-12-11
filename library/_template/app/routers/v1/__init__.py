from fastapi import APIRouter, Depends

from app.deps import require_token
from app.routers.v1 import categories, items

router = APIRouter(prefix="/v1", dependencies=[Depends(require_token)])
router.include_router(categories.router)
router.include_router(items.router)
