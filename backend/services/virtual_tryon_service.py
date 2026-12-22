
"""FASHN VTON 1.5 integration for FitMatcher."""

import io
import os
import tempfile
from pathlib import Path

from PIL import Image


SPACE_ID = "fashn-ai/fashn-vton-1.5"


class InvalidImageError(ValueError):
    """Raised only for bad user input (image, category, photo type)."""


def _open_image(image_bytes):
    """Validate and convert uploaded image to RGB."""
    try:
        image = Image.open(io.BytesIO(image_bytes))
        image.verify()

        image = Image.open(io.BytesIO(image_bytes))
        return image.convert("RGB")

    except Exception as exc:
        raise InvalidImageError("Invalid image uploaded.") from exc


def generate(
    person_bytes,
    garment_bytes,
    category="tops",
    garment_photo_type="flat-lay",
    fast=True
):
    """Generate a virtual try-on image using the public FASHN Space."""

    if category not in ("tops", "bottoms", "one-pieces"):
        raise InvalidImageError("Invalid clothing category.")

    if garment_photo_type not in ("model", "flat-lay"):
        raise InvalidImageError("Invalid garment photo type.")

    person = _open_image(person_bytes)
    garment = _open_image(garment_bytes)

    # Lower steps are faster; higher steps may improve details.
    steps = 20 if fast else 30

    from gradio_client import Client, handle_file

    with tempfile.TemporaryDirectory(
        prefix="fitmatcher_"
    ) as temp_dir:

        person_path = Path(temp_dir) / "person.png"
        garment_path = Path(temp_dir) / "garment.png"

        person.save(person_path, format="PNG")
        garment.save(garment_path, format="PNG")

        hf_token = os.getenv("HF_TOKEN", "").strip() or None

        try:
            client = Client(SPACE_ID, token=hf_token)
        except TypeError:
            # Older gradio_client versions use hf_token instead of token.
            client = Client(SPACE_ID, hf_token=hf_token)

        result = client.predict(
            handle_file(str(person_path)),
            handle_file(str(garment_path)),
            category,
            garment_photo_type,
            steps,
            1.5,
            42,
            True,
            api_name="/try_on"
        )

        # Gradio image outputs can be returned as a filepath.
        if isinstance(result, (list, tuple)):
            result = result[0]

        if isinstance(result, dict):
            result = result.get("path") or result.get("url")

        if isinstance(result, Image.Image):
            output_image = result.convert("RGB")

        elif isinstance(result, str):
            output_image = Image.open(result).convert("RGB")

        else:
            raise RuntimeError("FASHN returned an invalid image.")

        output = io.BytesIO()

        output_image.save(
            output,
            format="JPEG",
            quality=94,
            optimize=True
        )

        return output.getvalue()
