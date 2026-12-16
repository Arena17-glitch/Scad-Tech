from __future__ import annotations

import json
import logging
import os
from urllib.parse import quote

import requests

logger = logging.getLogger(__name__)


def _get_frappe_config() -> tuple[str, str, str] | None:
    """Return (url, api_key, api_secret) if all Frappe env vars are configured."""
    frappe_url = os.getenv("FRAPPE_URL", "").strip().rstrip("/")
    api_key = os.getenv("FRAPPE_API_KEY", "").strip()
    api_secret = os.getenv("FRAPPE_API_SECRET", "").strip()
    if not all([frappe_url, api_key, api_secret]):
        return None
    return frappe_url, api_key, api_secret


def _fetch_frappe_resource(
    doctype: str,
    fields: list[str],
    filters: list[list[str]] | None = None,
    limit: int = 50,
) -> list[dict]:
    """Fetch records for a Frappe DocType via the Resource API using token auth."""
    config = _get_frappe_config()
    if not config:
        return []
    frappe_url, api_key, api_secret = config

    headers = {
        "Authorization": f"token {api_key}:{api_secret}",
        "Accept": "application/json",
    }

    params: dict[str, str | int] = {
        "fields": json.dumps(fields),
        "limit_page_length": limit,
    }
    if filters:
        params["filters"] = json.dumps(filters)

    try:
        response = requests.get(
            f"{frappe_url}/api/resource/{doctype}",
            headers=headers,
            params=params,
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("data", [])
    except requests.exceptions.RequestException as exc:
        logger.warning("Frappe %s API Error: %s", doctype, exc)
        return []


def get_frappe_issues(status: str = "Open", limit: int = 50) -> list[dict]:
    """Fetch issues from Frappe's Resource API."""
    return _fetch_frappe_resource(
        doctype="Issue",
        fields=["name", "subject", "status", "raised_by", "description"],
        filters=[["status", "=", status]],
        limit=limit,
    )


def create_frappe_issue(
    subject: str,
    description: str = "",
    priority: str = "Medium",
    raised_by: str | None = None,
) -> tuple[dict | None, str | None]:
    """Create a new Issue in Frappe via POST /api/resource/Issue."""
    config = _get_frappe_config()
    if not config:
        return None, "Frappe integration is not configured."
    frappe_url, api_key, api_secret = config

    payload: dict[str, str] = {
        "subject": subject,
        "description": description,
        "priority": priority,
    }
    if raised_by:
        payload["raised_by"] = raised_by

    try:
        response = requests.post(
            f"{frappe_url}/api/resource/Issue",
            headers={
                "Authorization": f"token {api_key}:{api_secret}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("data"), None
    except requests.exceptions.RequestException as exc:
        detail = _extract_frappe_error(exc)
        logger.warning("Frappe Create Issue Error: %s", detail)
        return None, detail


def get_frappe_todos(status: str = "Open", limit: int = 50) -> list[dict]:
    """Fetch ToDo tasks from Frappe's Resource API."""
    return _fetch_frappe_resource(
        doctype="ToDo",
        fields=["name", "description", "priority", "date", "status"],
        filters=[["status", "=", status]],
        limit=limit,
    )


def create_frappe_todo(
    description: str,
    priority: str = "Medium",
    due_date: str | None = None,
) -> tuple[dict | None, str | None]:
    """Create a new ToDo in Frappe via POST /api/resource/ToDo."""
    config = _get_frappe_config()
    if not config:
        return None, "Frappe integration is not configured."
    frappe_url, api_key, api_secret = config

    payload: dict[str, str] = {
        "description": description,
        "priority": priority,
        "status": "Open",
    }
    if due_date:
        payload["date"] = due_date

    try:
        response = requests.post(
            f"{frappe_url}/api/resource/ToDo",
            headers={
                "Authorization": f"token {api_key}:{api_secret}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("data"), None
    except requests.exceptions.RequestException as exc:
        detail = _extract_frappe_error(exc)
        logger.warning("Frappe Create ToDo Error: %s", detail)
        return None, detail


def _extract_frappe_error(exc: requests.exceptions.RequestException) -> str:
    """Extract a concise error message from a Frappe HTTP exception."""
    resp = getattr(exc, "response", None)
    if resp is not None:
        try:
            body = resp.json()
            if body.get("exception"):
                return str(body["exception"]).split("\n")[0]
            if body.get("message"):
                return str(body["message"])
        except ValueError:
            pass
        return f"Frappe returned HTTP {resp.status_code}"
    return str(exc)


def send_frappe_email(
    to_email: str, subject: str, message: str
) -> tuple[bool, str | None]:
    """Queue an outgoing email via a whitelisted Frappe API Server Script."""
    config = _get_frappe_config()
    if not config or not to_email:
        return False, "Frappe integration is not configured."
    frappe_url, api_key, api_secret = config
    email_method = os.getenv("FRAPPE_EMAIL_METHOD", "send_notification_email").strip()

    headers = {
        "Authorization": f"token {api_key}:{api_secret}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "recipients": [to_email],
        "subject": subject,
        "message": message,
    }

    try:
        response = requests.post(
            f"{frappe_url}/api/method/{email_method}",
            headers=headers,
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
        return True, None
    except requests.exceptions.RequestException as exc:
        detail = _extract_frappe_error(exc)
        logger.warning("Frappe %s Error: %s", email_method, detail)
        return False, detail


def upload_frappe_file(file_obj, is_private: bool = True) -> dict | None:
    """Upload a file to Frappe's File DocType via /api/method/upload_file."""
    config = _get_frappe_config()
    if not config or file_obj is None:
        return None
    frappe_url, api_key, api_secret = config

    content_type = getattr(file_obj, "content_type", None) or "application/octet-stream"
    files = {"file": (file_obj.name, file_obj.read(), content_type)}
    data = {"is_private": 1 if is_private else 0}

    try:
        response = requests.post(
            f"{frappe_url}/api/method/upload_file",
            headers={
                "Authorization": f"token {api_key}:{api_secret}",
                "Accept": "application/json",
            },
            files=files,
            data=data,
            timeout=30,
        )
        response.raise_for_status()
        return response.json().get("message")
    except requests.exceptions.RequestException as exc:
        detail = _extract_frappe_error(exc)
        logger.warning("Frappe File Upload Error: %s", detail)
        return None


def get_frappe_user_profile(email: str) -> tuple[dict | None, str | None]:
    """Fetch a Frappe User record via GET /api/resource/User/{email}."""
    config = _get_frappe_config()
    if not config or not email:
        return None, "Frappe integration is not configured."
    frappe_url, api_key, api_secret = config

    encoded_email = quote(email, safe="")
    try:
        response = requests.get(
            f"{frappe_url}/api/resource/User/{encoded_email}",
            headers={
                "Authorization": f"token {api_key}:{api_secret}",
                "Accept": "application/json",
            },
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("data"), None
    except requests.exceptions.RequestException as exc:
        detail = _extract_frappe_error(exc)
        logger.warning("Frappe User Profile Fetch Error: %s", detail)
        return None, detail


def update_frappe_user_profile(
    email: str,
    first_name: str | None = None,
    middle_name: str | None = None,
    last_name: str | None = None,
    phone: str | None = None,
    username: str | None = None,
    gender: str | None = None,
    birth_date: str | None = None,
) -> tuple[dict | None, str | None]:
    """Update a Frappe User record via PUT /api/resource/User/{email}."""
    config = _get_frappe_config()
    if not config or not email:
        return None, "Frappe integration is not configured."
    frappe_url, api_key, api_secret = config

    payload: dict[str, str] = {}
    if first_name is not None:
        payload["first_name"] = first_name
    if middle_name is not None:
        payload["middle_name"] = middle_name
    if last_name is not None:
        payload["last_name"] = last_name
    if phone is not None:
        payload["phone"] = phone
        payload["mobile_no"] = phone
    if username is not None and username != "":
        payload["username"] = username
    if gender is not None:
        payload["gender"] = gender
    if birth_date is not None:
        payload["birth_date"] = birth_date

    if not payload:
        return None, "No profile fields provided to sync."

    encoded_email = quote(email, safe="")
    try:
        response = requests.put(
            f"{frappe_url}/api/resource/User/{encoded_email}",
            headers={
                "Authorization": f"token {api_key}:{api_secret}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("data"), None
    except requests.exceptions.RequestException as exc:
        detail = _extract_frappe_error(exc)
        logger.warning("Frappe User Profile Sync Error: %s", detail)
        return None, detail
