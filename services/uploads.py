"""Secure image upload handling powered by Pillow.

Uploads are validated by extension, size, real image structure and pixel count,
then re-encoded to a random filename. Re-encoding strips EXIF metadata and
neutralises files that merely pretend to be images.
"""

from __future__ import annotations

import uuid
from io import BytesIO
from pathlib import Path

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


class UploadError(ValueError):
    """Raised when an uploaded image fails validation."""


def _validate_extension(filename: str) -> str:
    if "." not in filename:
        raise UploadError("The photo must be a PNG, JPG or WEBP image.")
    extension = filename.rsplit(".", 1)[1].lower().strip()
    allowed = current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    if extension not in allowed:
        raise UploadError("Unsupported image type. Please upload a PNG, JPG or WEBP photo.")
    return extension


def save_item_image(file_storage) -> str | None:
    """Validate and store an uploaded image. Returns the generated filename."""
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return None

    _validate_extension(file_storage.filename)

    max_bytes = int(current_app.config["MAX_IMAGE_SIZE"])
    data = file_storage.stream.read(max_bytes + 1)
    if not data:
        raise UploadError("The selected photo is empty. Please choose another image.")
    if len(data) > max_bytes:
        raise UploadError("That photo is larger than 5 MB. Please upload a smaller image.")

    try:
        with Image.open(BytesIO(data)) as probe:
            image_format = (probe.format or "").upper()
            if image_format not in ALLOWED_FORMATS:
                raise UploadError("Unsupported image format. Please upload a PNG, JPG or WEBP photo.")
            width, height = probe.size
            if width < 10 or height < 10:
                raise UploadError("That image is too small to use. Please upload a clearer photo.")
            if width * height > int(current_app.config["MAX_IMAGE_PIXELS"]):
                raise UploadError("That image has unusually large dimensions. Please upload a regular photo.")
            probe.verify()

        with Image.open(BytesIO(data)) as image:
            image.load()
            image = ImageOps.exif_transpose(image)
            image.thumbnail(
                (int(current_app.config["MAX_IMAGE_DIMENSION"]), int(current_app.config["MAX_IMAGE_DIMENSION"])),
                Image.Resampling.LANCZOS,
            )

            canonical_ext = ALLOWED_FORMATS[image_format]
            buffer = BytesIO()
            if image_format == "JPEG":
                if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
                    rgba = image.convert("RGBA")
                    background = Image.new("RGB", rgba.size, (255, 255, 255))
                    background.paste(rgba, mask=rgba.getchannel("A"))
                    image = background
                elif image.mode != "RGB":
                    image = image.convert("RGB")
                image.save(buffer, format="JPEG", quality=88, optimize=True)
            elif image_format == "PNG":
                if image.mode not in ("RGB", "RGBA", "L"):
                    image = image.convert("RGBA")
                image.save(buffer, format="PNG", optimize=True)
            else:  # WEBP
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA")
                image.save(buffer, format="WEBP", quality=88, method=4)
    except UploadError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise UploadError("We could not read that image. Please upload a valid PNG, JPG or WEBP photo.") from None

    upload_folder = Path(current_app.config["UPLOAD_FOLDER"])
    upload_folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{canonical_ext}"
    target = upload_folder / filename
    try:
        target.write_bytes(buffer.getvalue())
    except OSError:
        raise UploadError("The photo could not be saved right now. Please try again.") from None
    return filename


def delete_item_image(filename: str | None) -> None:
    """Delete an uploaded image using only its basename (never a user-supplied path)."""
    if not filename:
        return
    safe_name = Path(filename).name
    if safe_name != filename:
        return
    upload_folder = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (upload_folder / safe_name).resolve()
    if target.parent != upload_folder:
        return
    try:
        target.unlink(missing_ok=True)
    except OSError:
        current_app.logger.warning("Could not remove upload %s", safe_name)
