"""Capture-Metadaten aus Still-EXIF und QuickTime/MOV (ffprobe).

Datum und Ort gehören in catalog.json — nie in den Dateinamen.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}

# Apple ISO6709: +51.5868+008.1867+000.000/  (lat lon [alt]/
ISO6709_RE = re.compile(
    r"^(?P<lat>[+-]\d+(?:\.\d+)?)"
    r"(?P<lon>[+-]\d+(?:\.\d+)?)"
    r"(?:(?P<alt>[+-]\d+(?:\.\d+)?))?"
    r"/?$"
)


def parse_iso6709(raw: str | None) -> dict[str, float] | None:
    if not raw:
        return None
    text = str(raw).strip()
    m = ISO6709_RE.match(text)
    if not m:
        return None
    out: dict[str, float] = {
        "lat": float(m.group("lat")),
        "lon": float(m.group("lon")),
    }
    if m.group("alt") is not None:
        out["alt"] = float(m.group("alt"))
    return out


def parse_media_datetime(raw: str | None) -> dt.datetime | None:
    """Parse EXIF / QuickTime / ISO-8601 Zeitstempel (mit oder ohne TZ)."""
    if not raw:
        return None
    text = str(raw).strip()
    if not text:
        return None
    # Normalize common forms
    text = text.replace("Z", "+00:00")
    # EXIF: 2022:03:15 19:21:38
    if re.match(r"^\d{4}:\d{2}:\d{2} ", text):
        text = text[:10].replace(":", "-") + text[10:]
    # Drop sub-second if present before offset: 2026-12-06T10:29:21.000000+00:00
    text = re.sub(r"(\d{2}:\d{2}:\d{2})\.\d+", r"\1", text)
    # Space → T for fromisoformat when needed
    if " " in text and "T" not in text:
        text = text.replace(" ", "T", 1)
    # +0100 → +01:00
    text = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", text)
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        pass
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y:%m:%d %H:%M:%S",
    ):
        try:
            return dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _comparable(when: dt.datetime) -> dt.datetime:
    if when.tzinfo is None:
        return when
    return when.astimezone(dt.timezone.utc).replace(tzinfo=None)


def ffprobe_format_tags(path: Path) -> dict[str, str]:
    if not shutil.which("ffprobe"):
        return {}
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if proc.returncode != 0 or not proc.stdout.strip():
        return {}
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {}
    tags = (payload.get("format") or {}).get("tags") or {}
    return {str(k): str(v) for k, v in tags.items()}


def read_video_capture(path: Path) -> dict[str, Any]:
    """QuickTime/MOV: creationdate bevorzugt, plus ISO6709-Ort."""
    tags = ffprobe_format_tags(path)
    out: dict[str, Any] = {
        "datetime": None,
        "source": None,
        "location": None,
        "device": {},
    }
    if not tags:
        return out

    # Aufnahmezeit: Apple creationdate schlägt Container creation_time (oft Export)
    qt = parse_media_datetime(tags.get("com.apple.quicktime.creationdate"))
    if qt:
        out["datetime"] = qt
        out["source"] = "quicktime"
    else:
        container = parse_media_datetime(tags.get("creation_time"))
        if container:
            out["datetime"] = container
            out["source"] = "container"

    iso = tags.get("com.apple.quicktime.location.ISO6709") or tags.get("location")
    coords = parse_iso6709(iso)
    if coords:
        loc: dict[str, Any] = {
            **coords,
            "iso6709": iso,
            "source": "quicktime",
        }
        acc = tags.get("com.apple.quicktime.location.accuracy.horizontal")
        if acc:
            try:
                loc["accuracy_m"] = float(acc)
            except ValueError:
                pass
        out["location"] = loc

    make = tags.get("com.apple.quicktime.make")
    model = tags.get("com.apple.quicktime.model")
    software = tags.get("com.apple.quicktime.software")
    device = {k: v for k, v in (("make", make), ("model", model), ("software", software)) if v}
    if device:
        out["device"] = device
    return out


def read_exif_datetime(path: Path) -> dt.datetime | None:
    """DateTimeOriginal / DateTime aus Bild-EXIF."""
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS

        try:
            import pillow_heif

            pillow_heif.register_heif_opener()
        except ImportError:
            pass
        with Image.open(path) as im:
            exif = im.getexif()
            if not exif:
                return None
            for tag_id in (36867, 306, 36868):
                raw = exif.get(tag_id)
                if not raw:
                    continue
                when = parse_media_datetime(str(raw).strip())
                if when:
                    return when
            tagged = {TAGS.get(k, k): v for k, v in exif.items()}
            for key in ("DateTimeOriginal", "DateTime", "DateTimeDigitized"):
                raw = tagged.get(key)
                if not raw:
                    continue
                when = parse_media_datetime(str(raw).strip())
                if when:
                    return when
    except Exception:
        pass
    try:
        import piexif

        exif_dict = piexif.load(str(path))
        for ifd in ("Exif", "0th"):
            block = exif_dict.get(ifd) or {}
            for key in (piexif.ExifIFD.DateTimeOriginal, piexif.ImageIFD.DateTime):
                raw = block.get(key)
                if not raw:
                    continue
                text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
                when = parse_media_datetime(text)
                if when:
                    return when
    except Exception:
        pass
    return None


def read_exif_gps(path: Path) -> dict[str, Any] | None:
    """Optional GPS aus Still-EXIF (wenn vorhanden)."""
    try:
        from PIL import Image
        from PIL.ExifTags import GPSTAGS

        with Image.open(path) as im:
            exif = im.getexif()
            if not exif:
                return None
            gps_ifd = exif.get_ifd(0x8825)
            if not gps_ifd:
                return None
            gps = {GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}

            def _ratio_to_float(value: Any) -> float:
                if isinstance(value, (tuple, list)) and len(value) == 3:
                    parts = []
                    for part in value:
                        if hasattr(part, "numerator"):
                            parts.append(float(part.numerator) / float(part.denominator or 1))
                        elif isinstance(part, (tuple, list)) and len(part) == 2:
                            parts.append(float(part[0]) / float(part[1] or 1))
                        else:
                            parts.append(float(part))
                    return parts[0] + parts[1] / 60.0 + parts[2] / 3600.0
                if hasattr(value, "numerator"):
                    return float(value.numerator) / float(value.denominator or 1)
                return float(value)

            lat = _ratio_to_float(gps["GPSLatitude"])
            lon = _ratio_to_float(gps["GPSLongitude"])
            if str(gps.get("GPSLatitudeRef", "N")).upper() in {"S", "SOUTH"}:
                lat = -lat
            if str(gps.get("GPSLongitudeRef", "E")).upper() in {"W", "WEST"}:
                lon = -lon
            out: dict[str, Any] = {"lat": lat, "lon": lon, "source": "exif"}
            if "GPSAltitude" in gps:
                alt = _ratio_to_float(gps["GPSAltitude"])
                if str(gps.get("GPSAltitudeRef", 0)) in {"1", "b'\\x01'", "Below Sea Level"}:
                    alt = -alt
                out["alt"] = alt
            return out
    except Exception:
        return None


def read_path_capture(path: Path) -> dict[str, Any]:
    ext = path.suffix.lower()
    if ext in VIDEO_EXTS:
        return read_video_capture(path)
    when = read_exif_datetime(path)
    loc = read_exif_gps(path)
    return {
        "datetime": when,
        "source": "exif" if when else None,
        "location": loc,
        "device": {},
    }


def best_capture(paths: list[Path]) -> dict[str, Any]:
    """Frühestes Capture-Datum über Members; Ort/Gerät vom ersten Treffer."""
    dated: list[tuple[dt.datetime, str, Path]] = []
    location: dict[str, Any] | None = None
    device: dict[str, str] = {}
    for p in paths:
        if not p.is_file():
            continue
        info = read_path_capture(p)
        when = info.get("datetime")
        src = info.get("source") or "unknown"
        if when is not None:
            # container-Zeit nur nutzen, wenn sonst nichts da
            dated.append((when, src, p))
        if location is None and info.get("location"):
            location = info["location"]
        if not device and info.get("device"):
            device = dict(info["device"])

    # Prefer quicktime/exif over container/mtime
    priority = {"quicktime": 0, "exif": 0, "container": 2, "mtime": 3, "unknown": 4}
    if dated:
        # Drop pure container stamps if a better source exists
        better = [d for d in dated if d[1] in {"quicktime", "exif"}]
        pool = better or dated
        when, source, _ = min(pool, key=lambda t: (priority.get(t[1], 9), _comparable(t[0])))
        return {
            "datetime": when,
            "source": source,
            "location": location,
            "device": device,
        }

    for p in paths:
        if p.is_file():
            return {
                "datetime": dt.datetime.fromtimestamp(p.stat().st_mtime),
                "source": "mtime",
                "location": location,
                "device": device,
            }
    return {"datetime": None, "source": "none", "location": location, "device": device}


def format_capture_datetime(when: dt.datetime) -> str:
    return when.replace(microsecond=0).isoformat()
