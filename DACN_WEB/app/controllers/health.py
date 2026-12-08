import logging

from fastapi import APIRouter
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import check_connection
from app.core.errors import AppError


router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/health", tags=["Vận hành"])
def health():
    try:
        check_connection()
    except SQLAlchemyError as exc:
        logger.warning("PostgreSQL không sẵn sàng (%s).", type(exc).__name__)
        raise AppError(503, "database_unavailable", "PostgreSQL không sẵn sàng.") from exc
    return {"status": "ok", "database": "ok"}
