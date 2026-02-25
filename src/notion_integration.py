"""Notion integration module.

Provides Notion client adapters for writing extracted reel entities.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from typing import Any
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from src.processor import ProcessedReel


NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


@dataclass(slots=True)
class NotionWriteResult:
    """Result object for Notion write operations."""

    success: bool
    page_id: str | None
    response: dict[str, Any]


class NotionIntegration:
    """Notion integration for storing processed reel entities."""

    def __init__(
        self,
        notion_token: str | None = None,
        database_id: str | None = None,
        parent_page_id: str | None = None,
        child_mode: str = "bulleted_list",
    ) -> None:
        token = notion_token or os.getenv("NOTION_API_KEY")
        if not token:
            raise RuntimeError("NOTION_API_KEY environment variable is not set.")

        if database_id and parent_page_id:
            raise ValueError("Provide either database_id or parent_page_id, not both.")
        if not database_id and not parent_page_id:
            raise ValueError("Either database_id or parent_page_id must be provided.")
        if child_mode not in {"bulleted_list", "sub_page"}:
            raise ValueError("child_mode must be 'bulleted_list' or 'sub_page'.")

        self.notion_token = token
        self.database_id = database_id
        self.parent_page_id = parent_page_id
        self.child_mode = child_mode

    def upsert_reel(self, reel: ProcessedReel) -> NotionWriteResult:
        """Create or update Notion records for extracted reel entities."""

        entities = reel.fields.get("entities", [])
        if not isinstance(entities, list):
            entities = []

        if self.database_id:
            results = [self._upsert_database_entity(entity, reel) for entity in entities]
            return NotionWriteResult(
                success=all(result.get("success", False) for result in results) if results else True,
                page_id=results[-1].get("id") if results else None,
                response={"mode": "database", "results": results, "count": len(results)},
            )

        results = [self._append_parent_entity(entity, reel) for entity in entities]
        return NotionWriteResult(
            success=all(result.get("success", False) for result in results) if results else True,
            page_id=self.parent_page_id,
            response={"mode": self.child_mode, "results": results, "count": len(results)},
        )

    def _upsert_database_entity(self, entity: dict[str, Any], reel: ProcessedReel) -> dict[str, Any]:
        name = str(entity.get("Name", "")).strip() or "Untitled"
        location = str(entity.get("Location", "")).strip()
        specialty = str(entity.get("Specialty", "")).strip()
        maps_url = _google_maps_search_url(name, location)

        query_payload = {
            "filter": {
                "and": [
                    {"property": "Name", "title": {"equals": name}},
                    {"property": "Location", "rich_text": {"equals": location}},
                ]
            },
            "page_size": 1,
        }
        query = self._request("POST", f"/databases/{self.database_id}/query", query_payload)
        existing = (query.get("results") or [None])[0]

        properties = {
            "Name": {"title": [{"text": {"content": name}}]},
            "Location": {"rich_text": [{"text": {"content": location}}]},
            "Specialty": {"rich_text": [{"text": {"content": specialty}}]},
            "Google Maps": {"url": maps_url},
            "Source URL": {"url": reel.source_url},
            "Reel ID": {"rich_text": [{"text": {"content": reel.reel_id}}]},
        }

        if existing:
            page_id = existing["id"]
            update = self._request("PATCH", f"/pages/{page_id}", {"properties": properties})
            return {"success": True, "action": "updated", "id": page_id, "name": name, "raw": update}

        create = self._request(
            "POST",
            "/pages",
            {
                "parent": {"database_id": self.database_id},
                "properties": properties,
            },
        )
        return {
            "success": True,
            "action": "created",
            "id": create.get("id"),
            "name": name,
            "raw": create,
        }

    def _append_parent_entity(self, entity: dict[str, Any], reel: ProcessedReel) -> dict[str, Any]:
        name = str(entity.get("Name", "")).strip() or "Untitled"
        location = str(entity.get("Location", "")).strip()
        specialty = str(entity.get("Specialty", "")).strip()
        
        is_language = location.lower() == "language"
        maps_url = _google_maps_search_url(name, location) if not is_language else None

        if self.child_mode == "sub_page":
            children = [
                _bulleted_block(f"Name: {name}"),
                _bulleted_block(f"Location: {location or 'N/A'}"),
                _bulleted_block(f"Specialty: {specialty or 'N/A'}"),
            ]
            if maps_url:
                children.append(_bulleted_block("Google Maps", maps_url))
            children.append(_bulleted_block("Source Reel", reel.source_url))
            
            result = self._request(
                "POST",
                "/pages",
                {
                    "parent": {"page_id": self.parent_page_id},
                    "properties": {
                        "title": {
                            "title": [
                                {
                                    "text": {
                                        "content": f"{name} ({location})" if location else name,
                                    }
                                }
                            ]
                        }
                    },
                    "children": children,
                },
            )
            return {
                "success": True,
                "action": "created_sub_page",
                "id": result.get("id"),
                "name": name,
                "raw": result,
            }

        append_result = self._request(
            "PATCH",
            f"/blocks/{self.parent_page_id}/children",
            {
                "children": [
                    _bulleted_block(
                        f"{name} | {location or 'N/A'} | {specialty or 'N/A'}",
                        maps_url,
                    ),
                ]
            },
        )
        return {
            "success": True,
            "action": "appended_bullet",
            "id": self.parent_page_id,
            "name": name,
            "raw": append_result,
        }

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{NOTION_API_BASE}{path}"
        data = json.dumps(payload or {}).encode("utf-8")
        request = Request(
            url,
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self.notion_token}",
                "Notion-Version": NOTION_VERSION,
                "Content-Type": "application/json",
            },
        )

        try:
            with urlopen(request, timeout=30) as response:
                body = response.read().decode("utf-8")
                return json.loads(body) if body else {}
        except HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Notion API error ({exc.code}): {raw}") from exc
        except URLError as exc:
            raise RuntimeError(f"Unable to reach Notion API: {exc}") from exc


def _google_maps_search_url(name: str, location: str) -> str:
    query = f"{name} {location}".strip()
    return f"https://www.google.com/maps/search/{quote_plus(query)}"


def _bulleted_block(text: str, link: str | None = None) -> dict[str, Any]:
    rich_text: list[dict[str, Any]] = [{"type": "text", "text": {"content": text}}]
    if link:
        rich_text.append({"type": "text", "text": {"content": " ", "link": None}})
        rich_text.append({"type": "text", "text": {"content": link, "link": {"url": link}}})

    return {
        "object": "block",
        "type": "bulleted_list_item",
        "bulleted_list_item": {"rich_text": rich_text},
    }
