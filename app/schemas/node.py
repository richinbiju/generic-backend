from typing import Any, Optional
from pydantic import Field, field_validator

from app.schemas.common import APIModel
from app.validation.validators import validate_labels, validate_properties, validate_identifier


class NodeCreate(APIModel):
    labels: list[str] = Field(min_length=1, max_length=16)
    properties: dict[str, Any] = Field(default_factory=dict)
    parent_id: Optional[str] = None
    relationship_type: Optional[str] = None

    @field_validator("labels")
    @classmethod
    def labels_are_valid(cls, value):
        return validate_labels(value)

    @field_validator("properties")
    @classmethod
    def properties_are_valid(cls, value):
        return validate_properties(value)

    @field_validator("relationship_type")
    @classmethod
    def rel_type_is_valid(cls, value):
        if value is not None:
            return validate_identifier(value, "relationship_type")
        return value

class NodePatch(APIModel):
    properties: dict[str, Any] = Field(min_length=1)

    @field_validator("properties")
    @classmethod
    def properties_are_valid(cls, value):
        return validate_properties(value, reserved_keys={"id"})