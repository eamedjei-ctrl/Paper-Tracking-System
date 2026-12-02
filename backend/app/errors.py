"""Every error leaves the API as {"error": "..."}, which is what the frontend reads."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message


class EntitlementError(ApiError):
    """The user's plan doesn't allow this (HTTP 402)."""

    def __init__(self, message: str):
        super().__init__(402, message)


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, e: ApiError):
        return JSONResponse({"error": e.message}, status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, e: RequestValidationError):
        first = e.errors()[0] if e.errors() else {}
        msg = first.get("msg", "Invalid request").removeprefix("Value error, ")
        return JSONResponse({"error": msg}, status_code=400)
