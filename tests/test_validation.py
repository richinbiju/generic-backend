import pytest
from pydantic import ValidationError

from app.schemas.node import NodeCreate, NodePatch
from app.schemas.relationship import RelationshipCreate


def test_node_create_accepts_generic_labels_and_properties():
    node = NodeCreate(
        labels=["Facility", "Equipment"],
        properties={"name": "Pump", "active": True, "capacity": 10.5},
    )
    assert node.labels == ["Facility", "Equipment"]


def test_node_create_rejects_unsafe_label():
    with pytest.raises(ValidationError):
        NodeCreate(labels=["Facility) MATCH (n) DELETE n //"], properties={})


def test_nested_json_property_is_rejected():
    with pytest.raises(ValidationError):
        NodeCreate(labels=["Facility"], properties={"metadata": {"x": 1}})


def test_patch_cannot_overwrite_id():
    with pytest.raises(ValidationError):
        NodePatch(properties={"id": "spoofed"})


def test_relationship_type_is_validated():
    with pytest.raises(ValidationError):
        RelationshipCreate(
            type="CONNECTED_TO]->(x) DELETE x //",
            source_id="a",
            target_id="b",
        )
