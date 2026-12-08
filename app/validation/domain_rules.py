from fastapi import HTTPException

# Defines allowed child nodes for a specific parent label and relationship type
ALLOWED_HIERARCHY = {
    "Enterprise": {
        "HAS_SITE": ["Site"],
        "HAS_NETWORK": ["Network"]
    },
    "Site": {
        "HAS_FACILITY": ["Facility"], # Allows Equipment, Well, Pipeline, Area, System
        "HAS_NETWORK": ["Network"]
    },
    "Network": {
        "CONTAINS": ["Facility"]
    },
    "Facility": {
        "HAS_SUBASSET": ["Facility", "Sensor"],
        "HAS_PORT": ["Port"],
        "HAS_PARAMETER": ["Parameter"]
    },
    "System": {
        "HAS_FACILITY": ["Facility"],   # functional grouping only
    },
    "Sensor": {
        "HAS_PROPERTY": ["Property"]
    }
}

# Valid hierarchy_type values per (parent_label, relationship_type).
# If a parent/rel combo is absent here, hierarchy_type is not checked against the parent
# (identifier-level validation still applies upstream via validate_hierarchy_type).
ALLOWED_PARENT_HIERARCHY_TYPES = {
    ("Enterprise", "HAS_SITE"):      {"physical", "functional"},
    ("Enterprise", "HAS_NETWORK"):   {"network"},
    ("Site",       "HAS_FACILITY"):  {"physical"},
    ("Site",       "HAS_NETWORK"):   {"network"},
    ("Network",    "CONTAINS"):      {"network"},
    ("Facility",   "HAS_SUBASSET"):  {"physical"},
    ("Facility",   "HAS_PORT"):      set(),
    ("Facility",   "HAS_PARAMETER"): set(),
    ("Sensor",     "HAS_PROPERTY"):  set(),
    ("System",     "HAS_FACILITY"):  {"functional"},
}

def validate_hierarchy(
    parent_labels: list[str],
    relationship_type: str,
    child_labels: list[str],
    hierarchy_type: str | None = None,
):
    # 1. Find the parent's primary label
    parent_type = None
    for p_label in parent_labels:
        if p_label in ALLOWED_HIERARCHY:
            parent_type = p_label
            break

    if not parent_type:
        raise HTTPException(
            status_code=400,
            detail=f"Parent node labels {parent_labels} cannot have children."
        )

    # 2. Check if relationship is allowed for this parent
    if relationship_type not in ALLOWED_HIERARCHY[parent_type]:
        raise HTTPException(
            status_code=400,
            detail=f"Relationship '{relationship_type}' is not allowed for {parent_type}."
        )

    # 3. Check if the child node label is allowed for this relationship
    allowed_children = ALLOWED_HIERARCHY[parent_type][relationship_type]

    is_valid_child = any(label in allowed_children for label in child_labels)

    if not is_valid_child:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Child labels {child_labels} are not allowed under {parent_type} "
                f"via {relationship_type}. Allowed: {allowed_children}"
            )
        )

    # 4. If we have an explicit (parent, rel) entry and a hierarchy_type was supplied,
    #    enforce that the value is one of the allowed values for this parent.
    if hierarchy_type is not None:
        allowed_h_types = ALLOWED_PARENT_HIERARCHY_TYPES.get((parent_type, relationship_type), set())
        if hierarchy_type not in allowed_h_types:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"hierarchy_type '{hierarchy_type}' is not valid for "
                    f"{parent_type} -[{relationship_type}]-> {child_labels}. "
                    f"Allowed: {sorted(allowed_h_types) or 'none'}"
                )
            )

    return True

ALLOWED_LABELS = {
    "Enterprise", "Site", "Network", "Facility", 
    "Equipment", "Well", "Pipeline", "System", "Area", 
    "Sensor", "Port", "Property", "Parameter", "Document", "Event", "CML", "GLTFNode", "GraphNode"
}

REQUIRED_PROPERTIES = {
    "Enterprise": ["id", "name"],
    "Site": ["id", "name", "kind"],
    "Network": ["id", "name"],
    "Facility": ["id", "name", "kind"],
    "Sensor": ["id", "name"],
    "Port": ["id", "name"],
    "Property": ["id", "tag_id", "unit"],
    "Parameter": ["id", "name"],
    "Document": ["id", "document_type", "revision", "status"],
    "Event": ["id", "event_type", "status", "start_time"]
}

def validate_labels(labels: list[str]):
    for label in labels:
        if label not in ALLOWED_LABELS:
            raise HTTPException(
                status_code=400, 
                detail=f"Label '{label}' is not allowed."
            )

def validate_required_properties(labels: list[str], properties: dict):
    for label in labels:
        if label in REQUIRED_PROPERTIES:
            for req_prop in REQUIRED_PROPERTIES[label]:
                if req_prop not in properties:
                    raise HTTPException(
                        status_code=400, 
                        detail=f"Node with label '{label}' requires property '{req_prop}'."
                    )

# port to port connection
def validate_relationship_endpoints(source_node: dict, target_node: dict, relationship_type: str):
    source_labels = source_node["labels"]
    target_labels = target_node["labels"]

    if relationship_type == "DEPICTS":
        if "Document" not in source_labels or "Facility" not in target_labels:
            raise HTTPException(400, "DEPICTS must flow from Document to Facility.")
    elif relationship_type == "HAS_DOCUMENT":
        if "Site" not in source_labels or "Document" not in target_labels:
            raise HTTPException(400, "HAS_DOCUMENT must flow from Site to Document.")

    # Event rules
    if relationship_type == "HAS_EVENT":
        if "Facility" not in source_labels or "Event" not in target_labels:
            raise HTTPException(400, "HAS_EVENT must flow from Facility to Event.")
    elif relationship_type == "TRIGGERED":
        if "Property" not in source_labels or "Event" not in target_labels:
            raise HTTPException(400, "TRIGGERED must flow from Property to Event.")


    if relationship_type == "CONNECTED_TO":
        # 1. Must be Port to Port
        if "Port" not in source_labels or "Port" not in target_labels:
            raise HTTPException(
                status_code=400,
                detail="CONNECTED_TO relationships can only exist between Port nodes."
            )
        
        # 2. Must be valid flow direction
        source_dir = source_node["properties"].get("flow_direction")
        target_dir = target_node["properties"].get("flow_direction")

        if not source_dir or not target_dir:
            raise HTTPException(
                status_code=400,
                detail="Both Ports must have a 'flow_direction' property (INLET, OUTLET, or BIDIRECTIONAL)."
            )

        valid_source = source_dir in ["OUTLET", "BIDIRECTIONAL"]
        valid_target = target_dir in ["INLET", "BIDIRECTIONAL"]

        if not valid_source or not valid_target:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid flow: {source_dir} cannot connect to {target_dir}. Source must be OUTLET/BIDIRECTIONAL, Target must be INLET/BIDIRECTIONAL."
            )

ALLOWED_HIERARCHY_TYPES = {
    "HAS_FACILITY": ["physical", "functional"],
    "CONTAINS": ["network"],
    "HAS_SUBASSET": ["physical"],
    "HAS_PORT": [],
    "HAS_PROPERTY": [],
    "HAS_PARAMETER": [],
    "CONNECTED_TO": [],
    "HAS_EVENT": [],
    "DEPICTS": [],
    "HAS_DOCUMENT": [],
    "TRIGGERED": [],
}

def validate_hierarchy_type(relationship_type: str, hierarchy_type: str):
    allowed = ALLOWED_HIERARCHY_TYPES.get(relationship_type)
    if allowed is None:
        raise HTTPException(400, f"Unknown relationship type '{relationship_type}'.")
    if hierarchy_type not in allowed:
        raise HTTPException(400, f"'{relationship_type}' cannot be '{hierarchy_type}'. Allowed: {allowed}")

