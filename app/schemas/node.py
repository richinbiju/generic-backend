from typing import Any
from pydantic import Field, field_validator

from app.schemas.common import APIModel
from app.validation.validators import validate_labels, validate_properties


class NodeCreate(APIModel):
    labels: list[str] = Field(min_length=1, max_length=16)
    properties: dict[str, Any] = Field(default_factory=dict)

    @field_validator("labels")
    @classmethod
    def labels_are_valid(cls, value):
        return validate_labels(value)

    @field_validator("properties")
    @classmethod
    def properties_are_valid(cls, value):
        return validate_properties(value)


class NodePatch(APIModel):
    properties: dict[str, Any] = Field(min_length=1)

    @field_validator("properties")
    @classmethod
    def properties_are_valid(cls, value):
        return validate_properties(value, reserved_keys={"id"})
