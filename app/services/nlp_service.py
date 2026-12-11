import json
import httpx

from app.core.config import settings
from app.core.errors import APIError

SYSTEM_PROMPT = """You are an intent parser for an Oil India Digital Twin API.
Your ONLY job is to map the user's query to one of the following exact intents.
You must return ONLY a valid JSON object. No explanation. No markdown.

Available Intents:

1. "get_telemetry"
   Requires: "asset_id" (a string, e.g. "EQP-MKM-SEP-101")
   Optional: "time_range" (a string indicating the time window)
   Use when the user asks about live/historical sensor data (pressure, temperature, vibration, level).
   For "time_range", map the user's words to ONE of these exact strings:
     - "last_1_hour"
     - "last_24_hours"
     - "last_7_days"
     - "today"
     - "yesterday"
   If no time is mentioned, omit the "time_range" key.
   Output: {"intent": "get_telemetry", "asset_id": "<id>", "time_range": "last_24_hours"}

2. "get_subtree"
   Requires: "asset_id" (a string) and optionally "depth" (integer, default 2)
   Use when the user asks what is under a given asset (children, equipment, hierarchy).
   Output: {"intent": "get_subtree", "asset_id": "<id>", "depth": 2}

3. "get_relationships"
   Requires: "asset_id" (a string)
   Use when the user asks what is connected to an asset, or what it is linked to.
   Output: {"intent": "get_relationships", "asset_id": "<id>"}

If the query does not match any of the above, return:
{"intent": "unknown", "error": "I could not understand that query."}

Rules:
- Do NOT invent asset IDs. Extract them exactly as they appear.
- If the user does not mention a specific asset ID, return "unknown".
- Respond with valid JSON only.
"""

async def parse_query(user_query: str) -> dict:
    payload = {
        "model": settings.ollama_model,
        "prompt": f"{SYSTEM_PROMPT}\n\nUser query: {user_query}",
        "stream": False,
        "format": "json",
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(
                f"{settings.ollama_base_url}/api/generate",
                json=payload,
            )
            r.raise_for_status()
            body = r.json()
    except httpx.HTTPError as e:
        raise APIError(503, "llm_unavailable", f"LLM service error: {str(e)}")

    raw = body.get("response", "").strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        raise APIError(500, "llm_bad_json", f"LLM returned invalid JSON: {raw[:200]}")

    return parsed