"""Reel processing module.

Transforms raw scraped reel data into normalized records using OpenAI.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from typing import Any

from openai import OpenAI

from src.scraper import ReelRawData


@dataclass(slots=True)
class ProcessedReel:
    """Normalized reel record ready for persistence/integrations."""

    reel_id: str
    source_url: str
    processed_at: datetime
    fields: dict[str, Any]


class ReelProcessor:
    """Processor that extracts restaurant/activity entities via OpenAI."""

    def __init__(self, model: str = "gpt-4o-mini") -> None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY environment variable is not set.")
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def process(self, raw_reel: ReelRawData) -> ProcessedReel:
        """Convert raw reel payload into structured entities."""

        text_blob = _build_text_blob(raw_reel.payload)
        entities = self._extract_entities(text_blob)
        normalized_fields: dict[str, Any] = {
            "entities": entities,
            "source_text": text_blob,
            "raw_payload": raw_reel.payload,
        }
        return ProcessedReel(
            reel_id=raw_reel.reel_id,
            source_url=raw_reel.source_url,
            processed_at=datetime.now(tz=timezone.utc),
            fields=normalized_fields,
        )

    def _extract_entities(self, text_blob: str) -> list[dict[str, Any]]:
        """Extract structured records from caption/metadata text."""

        if not text_blob.strip():
            return []

        completion = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a travel assistant. Your goal is to extract ANY and ALL useful information "
                        "from social media captions related to a trip. This includes but is not limited to: "
                        "restaurants, cafes, bars, sightseeing spots, museums, shops, hotels, travel tips, "
                        "local customs, Japanese words/phrases, transport info, or specific items to buy. "
                        "Be extremely general and inclusive—if it's useful for a traveler, extract it. "
                        "Return valid JSON only."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "Extract all useful travel information from the text. "
                        "Return JSON as: "
                        '{"items":[{"Name":"Entity or Tip Name","Location":"Physical location, \'Language\', or \'General Tip\'","Specialty":"Description, meaning, or why it is useful","Links":["..."]}]}. '
                        "If there is nothing useful, return {\"items\":[]}. "
                        "Include every unique piece of information."
                        f"\n\nTEXT:\n{text_blob}"
                    ),
                },
            ],
        )
        content = completion.choices[0].message.content or '{"items":[]}'
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            return []

        items = parsed.get("items", [])
        if not isinstance(items, list):
            return []

        normalized: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            links = item.get("Links", [])
            if isinstance(links, str):
                links = [links]
            if not isinstance(links, list):
                links = []
            normalized.append(
                {
                    "Name": str(item.get("Name", "")).strip(),
                    "Location": str(item.get("Location", "")).strip(),
                    "Specialty": str(item.get("Specialty", "")).strip(),
                    "Links": [str(link).strip() for link in links if str(link).strip()],
                }
            )
        return normalized


def _build_text_blob(payload: dict[str, Any]) -> str:
    """Build unified extraction text from caption and selected metadata."""

    caption = str(payload.get("caption", "")).strip()
    metadata = payload.get("metadata", {})
    parts: list[str] = []
    if caption:
        parts.append(f"Caption:\n{caption}")

    if isinstance(metadata, dict):
        for key in (
            "title",
            "description",
            "uploader",
            "channel",
            "webpage_url",
            "original_url",
        ):
            value = metadata.get(key)
            if value:
                parts.append(f"{key}: {value}")

    return "\n\n".join(parts).strip()
