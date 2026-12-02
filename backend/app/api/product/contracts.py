"""Shared, explicit product API input and output contracts."""

from decimal import Decimal
import re
from typing import Annotated, Generic, TypeVar

from fastapi import Path, Query
from pydantic import (
    AfterValidator, AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field,
    PlainSerializer, StringConstraints,
)


MAX_BIGINT = 9223372036854775807
MAX_OFFSET = 10_000


def check_reference(value: str) -> str:
    if int(value) > MAX_BIGINT:
        raise ValueError("Identifier exceeds PostgreSQL bigint")
    return value


def timestamp_input(value: object) -> object:
    if not isinstance(value, str) or re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})",
        value,
    ) is None:
        raise ValueError("An RFC 3339 timestamp with an explicit offset is required")
    return value


Reference = Annotated[
    str, StringConstraints(strict=True, pattern=r"^[1-9][0-9]{0,18}$"),
    AfterValidator(check_reference),
]
ResourcePath = Annotated[Reference, Path()]
ID = Annotated[int, Field(strict=True, ge=1, le=MAX_BIGINT), PlainSerializer(str, return_type=str)]
Money = Annotated[Decimal, Field(allow_inf_nan=False), PlainSerializer(lambda n: format(n, ".2f"), return_type=str)]
InputTime = Annotated[AwareDatetime, Field(strict=False), BeforeValidator(timestamp_input)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Projection(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PageQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=MAX_OFFSET)


class SearchPage(PageQuery):
    q: str | None = Field(default=None, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$")


Paging = Annotated[PageQuery, Query()]
Search = Annotated[SearchPage, Query()]
Item = TypeVar("Item")


class Page(Projection, Generic[Item]):
    items: list[Item]
    has_more: bool
    next_offset: int | None = None
    next_cursor: str | None = None


class ErrorResponse(Projection):
    code: str
    message: str
