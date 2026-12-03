"""Data for /ejemplo: preloaded photos and example measurements.

Photos: assets/examples/ (owner: Juan D), up to 3 images, sorted by name.
Measurements: generated from the checklist thresholds so the example always
has one red point and the rest green. This is demo input data (what a user
would type), not a verdict: the light still comes from evaluate().
"""

from pathlib import Path

from core.models import Measurement

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "assets" / "examples"
PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_EXAMPLE_PHOTOS = 3


def example_photo_paths() -> list[Path]:
    if not EXAMPLES_DIR.is_dir():
        return []
    photos = sorted(
        p for p in EXAMPLES_DIR.iterdir() if p.is_file() and p.suffix.lower() in PHOTO_EXTENSIONS
    )
    return photos[:MAX_EXAMPLE_PHOTOS]


def example_measurements(checklist) -> list[Measurement]:
    """First measurement point fails, the others meet the threshold exactly."""
    result = []
    # Points with a pending threshold (value: null) get no example value -> gray.
    points = [p for p in checklist.points
              if p.kind == "measurement" and p.threshold and p.threshold.value is not None]
    for i, p in enumerate(points):
        t = p.threshold
        if i == 0:
            value = t.value * 1.5 if t.operator == "<=" else t.value * 0.5
        else:
            value = t.value
        result.append(Measurement(point_id=p.id, value=round(value, 1), unit=t.unit))
    return result
