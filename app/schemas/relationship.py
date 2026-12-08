from typing import Any
from pydantic import Field, field_validator, model_validator

from app.schemas.common import APIModel
from app.validation.validators import validate_identifier, validate_properties


# Mirror of app.services.graph_service._HIERARCHY_REL_TYPES.
# Kept local so schemas don't depend on services (would be a layering inversion).
_HIERARCHY_REL_TYPES = {
    "HAS_SITE", "HAS_NETWORK", "HAS_FACILITY", "CONTAINS",
    "HAS_SUBASSET", "HAS_PORT", "HAS_PARAMETER", "HAS_PROPERTY",
}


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
        return validate_properties(value, reserved_keys={"source_id", "target_id", "type"})

    @model_validator(mode="after")
    def hierarchy_type_required_for_hierarchy_rels(self):
        if self.type in _HIERARCHY_REL_TYPES:
            h_type = self.properties.get("hierarchy_type")
            if h_type is None:
                raise ValueError(
                    f"Relationship type '{self.type}' requires a "
                    f"'hierarchy_type' property (e.g. 'physical' or 'functional')."
                )
        return self


class RelationshipPatch(APIModel):
    properties: dict[str, Any] = Field(min_length=1)

    @field_validator("properties")
    @classmethod
    def properties_are_valid(cls, value):
        return validate_properties(value, reserved_keys={"source_id", "target_id", "type"})