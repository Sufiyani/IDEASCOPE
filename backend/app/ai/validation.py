"""Turn a Pydantic model into the strict JSON schema Claude's structured outputs expect.

Claude's `output_config.format` guarantees the answer matches the schema, but the
schema must be strict: every object lists all its properties as required and
allows no extra properties. Pydantic's own schema uses `$ref` links and adds
titles and defaults, so this module inlines the links and removes the extras.
The answer is still validated with the Pydantic model afterwards.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

_DROP_KEYS = {"title", "default", "examples"}


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    definitions = schema.pop("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, list):
            return [resolve(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return resolve(definitions[node["$ref"].split("/")[-1]])
        cleaned = {key: resolve(value) for key, value in node.items() if key not in _DROP_KEYS}
        if isinstance(node.get("properties"), dict):
            # Keys inside "properties" are field names, not schema keywords: a field may
            # be called "title" or "default" and must be kept.
            cleaned["properties"] = {
                name: resolve(value) for name, value in node["properties"].items()
            }
        if cleaned.get("type") == "object":
            cleaned["additionalProperties"] = False
            cleaned["required"] = list(cleaned.get("properties", {}))
        return cleaned

    return resolve(schema)
