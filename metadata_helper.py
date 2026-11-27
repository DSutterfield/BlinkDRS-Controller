"""
Helpers for fetching Blink event metadata and writing sidecar JSON files
next to each downloaded MP4.
"""
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional


def metadata_path_for(mp4_path: Path) -> Path:
    """Return the sidecar JSON path for a given MP4 file."""
    return mp4_path.with_suffix(".json")


def detection_summary(metadata_str: str) -> dict:
    """Parse the Blink 'metadata' field (a JSON string) into a clean summary."""
    if not metadata_str:
        return {"cv_detection": [], "pts_length_ms": None}
    try:
        meta = json.loads(metadata_str)
        return {
            "cv_detection": meta.get("cv_detection", []) or [],
            "pts_length_ms": meta.get("pts_length_ms"),
        }
    except (json.JSONDecodeError, TypeError):
        return {"cv_detection": [], "pts_length_ms": None}


def event_to_sidecar(event: dict) -> dict:
    """Convert a raw Blink media event into the data we want to store."""
    meta = detection_summary(event.get("metadata", ""))
    sidecar = {
        "id": event.get("id"),
        "device_name": event.get("device_name"),
        "device_type": event.get("device"),

        # 2026-08-13 - Dan/Sage:
        # Preserve the Blink system identity and recorded-clip thumbnail.
        # These fields support the three-column Recorded Clips display.
        "network_id": event.get("network_id"),
        "network_name": event.get("network_name"),
        "thumbnail": event.get("thumbnail"),

        "created_at": event.get("created_at"),
        "updated_at": event.get("updated_at"),
        "watched": event.get("watched"),
        "source": event.get("source"),
        "type": event.get("type"),
        "cv_detection": meta["cv_detection"],
        "duration_ms": meta["pts_length_ms"],
        "time_zone": event.get("time_zone"),
    }
    if event.get('cloud_api') == 4:
        for name in ('cloud_api', 'account_id', 'device_id', 'media', 'inventory_identity'):
            sidecar[name] = event[name]
        if sidecar['duration_ms'] is None:
            sidecar['duration_ms'] = event.get('clip_length_ms')
    return sidecar


def filename_to_timestamp(filename: str) -> Optional[datetime]:
    """
    Extract the timestamp from a blinkpy-style filename like:
      'outdoor-4-front-2026-04-27t10-55-50-00-00.mp4'
    Returns naive UTC datetime, or None if not parseable.
    """
    m = re.search(
        r"(\d{4})-(\d{2})-(\d{2})t(\d{2})-(\d{2})-(\d{2})",
        filename.lower(),
    )
    if not m:
        return None
    try:
        y, mo, d, h, mi, s = map(int, m.groups())
        return datetime(y, mo, d, h, mi, s)
    except ValueError:
        return None


def event_timestamp(event: dict) -> Optional[datetime]:
    """Parse the created_at field of a Blink event into a naive UTC datetime."""
    created = event.get("created_at", "")
    if not created:
        return None
    try:
        return datetime.fromisoformat(created.replace("+00:00", "")).replace(
            microsecond=0
        )
    except ValueError:
        return None


def match_event_to_file(event: dict, mp4_files: list) -> Optional[Path]:
    """
    Match a Blink media event to its exact downloaded MP4.

    The camera slug and filename timestamp must exactly match the
    event's device_name and created_at.  Do not use a time tolerance:
    closely spaced motion events can otherwise be associated with
    the wrong recording.
    """
    event_dt = event_timestamp(event)
    if event_dt is None:
        return None

    device_name = event.get("device_name", "")
    if not device_name:
        return None

    device_slug = re.sub(
        r"[^a-z0-9]+",
        "-",
        device_name.lower(),
    ).strip("-")

    expected_stem = (
        f"{device_slug}-"
        f"{event_dt.strftime('%Y-%m-%dt%H-%M-%S')}"
        "-00-00"
    )

    for mp4 in mp4_files:
        if mp4.stem.lower() == expected_stem:
            return mp4

    return None

def write_sidecar(mp4_path: Path, event: dict) -> None:
    """Write the sidecar JSON file for a given MP4."""
    sidecar = metadata_path_for(mp4_path)
    sidecar.write_text(json.dumps(event_to_sidecar(event), indent=2))


def read_sidecar(mp4_path: Path) -> Optional[dict]:
    """Read the sidecar JSON for a given MP4. Returns None if missing."""
    sidecar = metadata_path_for(mp4_path)
    if not sidecar.exists():
        return None
    try:
        return json.loads(sidecar.read_text())
    except (json.JSONDecodeError, OSError):
        return None
