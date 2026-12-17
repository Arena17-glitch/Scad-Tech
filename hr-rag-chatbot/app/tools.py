"""Mock HR/attendance tools exposed to the Groq LLM via OpenAI-style tool calling."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

# Fake employee leave balances for local development and evaluation.
_MOCK_LEAVE_BALANCES: dict[str, dict[str, Any]] = {
    "EMP001": {
        "employee_id": "EMP001",
        "name": "Aarav Sharma",
        "department": "Engineering",
        "annual_leave_total": 18,
        "annual_leave_used": 6,
        "annual_leave_remaining": 12,
        "sick_leave_remaining": 8,
        "casual_leave_remaining": 4,
        "attendance_percentage": 96.5,
    },
    "EMP002": {
        "employee_id": "EMP002",
        "name": "Priya Nair",
        "department": "Human Resources",
        "annual_leave_total": 18,
        "annual_leave_used": 3,
        "annual_leave_remaining": 15,
        "sick_leave_remaining": 10,
        "casual_leave_remaining": 5,
        "attendance_percentage": 98.2,
    },
    "EMP003": {
        "employee_id": "EMP003",
        "name": "Rohan Verma",
        "department": "Operations",
        "annual_leave_total": 18,
        "annual_leave_used": 10,
        "annual_leave_remaining": 8,
        "sick_leave_remaining": 5,
        "casual_leave_remaining": 2,
        "attendance_percentage": 92.0,
    },
}

_MOCK_TODAYS_BIRTHDAYS: list[dict[str, str]] = [
    {"name": "Neha Kulkarni", "department": "Design"},
    {"name": "Vikram Mehta", "department": "Engineering"},
]

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_leave_balance",
            "description": (
                "Retrieve the personal leave balance and attendance percentage for the "
                "authenticated employee. Never request another employee's ID."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string",
                        "description": "The authenticated employee ID (e.g. EMP001).",
                    }
                },
                "required": ["employee_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_todays_birthdays",
            "description": "Get the list of employees celebrating their birthday today.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
]

_TOOL_INTENT_PATTERN = re.compile(
    r"\b(leave balance|remaining leave|pto balance|sick leave balance|casual leave balance|"
    r"my leave|my attendance|my balance|birthday|birthdays|emp\d+)\b",
    re.IGNORECASE,
)


def is_tool_query(question: str) -> bool:
    """Return True if the question likely requires live/personal HR tool data."""
    return bool(_TOOL_INTENT_PATTERN.search(question))


def get_leave_balance(employee_id: str) -> dict[str, Any]:
    """Return mock leave balance details for the given employee_id."""
    normalized = employee_id.strip().upper()
    record = _MOCK_LEAVE_BALANCES.get(normalized)
    if record is None:
        return {
            "error": f"No leave balance record found for employee_id '{normalized}'."
        }
    return dict(record)


def get_todays_birthdays() -> dict[str, Any]:
    """Return mock employee birthdays for today's date."""
    return {
        "date": date.today().isoformat(),
        "birthdays": list(_MOCK_TODAYS_BIRTHDAYS),
    }


def execute_tool(
    tool_name: str,
    tool_input: dict[str, Any],
    authenticated_employee_id: str,
) -> dict[str, Any]:
    """Execute an HR tool while enforcing employee_id isolation."""
    auth_id = authenticated_employee_id.strip().upper()

    if tool_name == "get_leave_balance":
        requested_raw = str(tool_input.get("employee_id") or auth_id).strip().upper()
        # Strict authorization guard: never allow accessing another employee's record.
        if requested_raw != auth_id:
            return {
                "error": (
                    f"Access denied: authenticated as '{auth_id}'. "
                    f"You may only view your own leave balance."
                )
            }
        return get_leave_balance(auth_id)

    if tool_name == "get_todays_birthdays":
        return get_todays_birthdays()

    return {"error": f"Unknown tool: {tool_name}"}
