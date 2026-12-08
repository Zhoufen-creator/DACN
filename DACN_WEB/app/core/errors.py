import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException


logger = logging.getLogger(__name__)


class AppError(HTTPException):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(
            status, {"code": code, "message": message},
            headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
        )


async def http_error(request: Request, exc: StarletteHTTPException):
    detail = exc.detail if isinstance(exc, AppError) else {"code": "http_error", "message": exc.detail}
    return JSONResponse(status_code=exc.status_code, content={"error": detail}, headers=exc.headers)


async def validation_error(request: Request, exc: RequestValidationError):
    locations = [
        {"location": list(item["loc"]), "type": item["type"]} for item in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"error": {
        "code": "validation_error", "message": "Dữ liệu đầu vào không hợp lệ.", "details": locations,
    }})


async def database_error(request: Request, exc: SQLAlchemyError):
    logger.error("Lỗi cơ sở dữ liệu tại %s (%s)", route_name(request), type(exc).__name__)
    return JSONResponse(status_code=503, content={"error": {
        "code": "database_error", "message": "Cơ sở dữ liệu không xử lý được yêu cầu.",
    }})


async def unexpected_error(request: Request, exc: Exception):
    logger.error("Lỗi khi xử lý yêu cầu tại %s (%s)", route_name(request), type(exc).__name__)
    return JSONResponse(status_code=500, content={"error": {
        "code": "internal_error", "message": "Không thể xử lý yêu cầu.",
    }})


def route_name(request: Request):
    return getattr(request.scope.get("route"), "path", "<unknown>")


def register_error_handlers(app: FastAPI):
    app.add_exception_handler(StarletteHTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(SQLAlchemyError, database_error)
