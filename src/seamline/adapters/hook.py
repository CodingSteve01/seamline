"""Claude Code hook input: the JSON a PostToolUse hook gets on stdin, reduced to the file the tool call wrote."""

from __future__ import annotations

import json


def edited_files(payload: str) -> list[str]:
    """`{"tool_input": {"file_path": …}}` from Edit, Write and MultiEdit. Anything else: no file, nothing to judge."""
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return []
    tool_input = data.get("tool_input") if isinstance(data, dict) else None
    path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    return [path] if isinstance(path, str) and path else []
