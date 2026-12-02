"""Shapes shared by many endpoints."""

from typing import Annotated

from fastapi import Query
from pydantic import AfterValidator, BaseModel, EmailStr, Field

# Passwords: at least 8 characters. At most 72 because bcrypt ignores anything longer.
Password = Annotated[str, Field(min_length=8, max_length=72)]
# Emails are checked for a valid shape and stored lowercase so "Ama@X.com" == "ama@x.com".
Email = Annotated[EmailStr, AfterValidator(lambda v: v.lower())]


class Page[T](BaseModel):
    """One page of a long list: {"items": [...], "total": 57, "page": 1, "size": 20}."""

    items: list[T]
    total: int
    page: int
    size: int


class PageParams:
    """?page=1&size=20 query parameters. Use as `params: PageParams = Depends()`."""

    def __init__(self, page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
        self.page = page
        self.size = size


class Message(BaseModel):
    message: str
