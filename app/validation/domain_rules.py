from fastapi import HTTPException

# Defines allowed child nodes for a specific parent label and relationship type
ALLOWED_HIERARCHY = {
    "Enterprise": {
        "HAS_SITE": ["Site"]
    },
    "Site": {
        "HAS_FACILITY": ["Facility"], # Allows Equipment, Well, Pipeline, Area, System
        "HAS_NETWORK": ["Network"]
    },
    "Network": {
        "CONTAINS": ["Facility"]
    },
    "Facility": {
        # A Facility can contain sub-components (Facility), Sensors, Ports, or Parameters
        "HAS_SUBASSET": ["Facility", "Sensor", "Port"], 
        "HAS_PARAMETER": ["Parameter"]
    },
    "Sensor": {
        "HAS_PROPERTY": ["Property"]
    }
}

def validate_hierarchy(parent_labels: list[str], relationship_type: str, child_labels: list[str]):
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
            detail=f"Child labels {child_labels} are not allowed under {parent_type} via {relationship_type}. Allowed: {allowed_children}"
        )
    
    return True