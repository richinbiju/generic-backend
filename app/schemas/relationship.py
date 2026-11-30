from typing import Any
from pydantic import Field, field_validator

from app.schemas.common import APIModel
from app.validation.validators import validate_identifier, validate_properties


class RelationshipCreate(APIModel):
    type: str
    source_id: str
    target_id: str
    properties: dict[str, Any] = Field(default_factory=dict)

    @field_validator("type")
    @classmethod
    def type_is_valid(cls, value):
        return validate_identifier(value, "relationship type")

    @field_validator("source_id", "target_id")
    @classmethod
    def endpoint_ids_are_valid(cls, value):
        if not value or not value.strip():
            raise ValueError("Endpoint IDs cannot be empty")
        return value

    @field_validator("properties")
    @classmethod
    def properties_are_valid(cls, value):
        return validate_properties(value, reserved_keys={"id", "source_id", "target_id", "type"})


class RelationshipPatch(APIModel):
    properties: dict[str, Any] = Field(min_length=1)

    @field_validator("properties")
    @classmethod
    def properties_are_valid(cls, value):
        return validate_properties(value, reserved_keys={"id", "source_id", "target_id", "type"})
