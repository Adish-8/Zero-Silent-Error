from io import BytesIO
from math import atan2, degrees

import cv2
import fitz
import numpy as np
from PIL import Image, ImageSequence, UnidentifiedImageError

from .ai_providers import PageImage


MAX_PAGES = 20
MAX_IMAGE_PIXELS = 25_000_000
MAX_RENDER_EDGE = 1800
SUPPORTED_IMAGE_FORMATS = frozenset({
    "BMP", "DDS", "GIF", "ICO", "JPEG", "PCX", "PNG", "PPM", "TGA", "TIFF", "WEBP",
})


class UnsupportedDocumentType(ValueError):
    pass


def _jpeg_page(image: Image.Image, page_number: int) -> PageImage:
    if image.width * image.height > MAX_IMAGE_PIXELS:
        raise ValueError("Image dimensions exceed the safe 25-megapixel limit.")
    image = image.convert("RGB")
    image.thumbnail((MAX_RENDER_EDGE, MAX_RENDER_EDGE), Image.Resampling.LANCZOS)
    output = BytesIO()
    image.save(output, format="JPEG", quality=90, optimize=True)
    return PageImage(page_number, "image/jpeg", output.getvalue())


def pages_from_upload(contents: bytes, is_pdf: bool) -> list[PageImage]:
    if is_pdf:
        try:
            document = fitz.open(stream=contents, filetype="pdf")
        except (fitz.FileDataError, ValueError) as error:
            raise ValueError("The uploaded PDF could not be opened.") from error
        try:
            if not 1 <= document.page_count <= MAX_PAGES:
                raise ValueError(f"PDF must contain between 1 and {MAX_PAGES} pages.")
            pages: list[PageImage] = []
            for index, page in enumerate(document):
                scale = min(2.0, MAX_RENDER_EDGE / max(page.rect.width, page.rect.height))
                pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                image = Image.open(BytesIO(pixmap.tobytes("png")))
                pages.append(_jpeg_page(image, index + 1))
            return pages
        finally:
            document.close()

    try:
        image = Image.open(BytesIO(contents))
    except UnidentifiedImageError as error:
        raise UnsupportedDocumentType(
            "Unsupported document. Upload a PDF or a BMP, GIF, JPEG, PNG, TIFF, or WEBP image."
        ) from error
    except Image.DecompressionBombError as error:
        raise ValueError("Image dimensions exceed the safe 25-megapixel limit.") from error
    except OSError as error:
        raise ValueError("The uploaded image could not be decoded.") from error

    with image:
        image_format = (image.format or "").upper()
        if image_format not in SUPPORTED_IMAGE_FORMATS:
            raise UnsupportedDocumentType(
                "Unsupported image format. Upload a BMP, GIF, JPEG, PNG, TIFF, or WEBP image."
            )
        try:
            frame_count = getattr(image, "n_frames", 1)
            if not 1 <= frame_count <= MAX_PAGES:
                raise ValueError(f"Image must contain between 1 and {MAX_PAGES} frames.")
            pages = []
            for page_number, frame in enumerate(ImageSequence.Iterator(image), start=1):
                if frame.width * frame.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image dimensions exceed the safe 25-megapixel limit.")
                pages.append(_jpeg_page(frame.copy(), page_number))
            return pages
        except Image.DecompressionBombError as error:
            raise ValueError("Image dimensions exceed the safe 25-megapixel limit.") from error
        except OSError as error:
            raise ValueError("The uploaded image could not be decoded.") from error


def quality_metrics(pages: list[PageImage]) -> tuple[float, float]:
    variances: list[float] = []
    skew_angles: list[float] = []
    for page in pages:
        encoded = np.frombuffer(page.content, dtype=np.uint8)
        image = cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise ValueError("Could not decode a normalized document page.")
        variances.append(float(cv2.Laplacian(image, cv2.CV_64F).var()))
        edges = cv2.Canny(image, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180, threshold=80,
            minLineLength=max(40, min(image.shape) // 8), maxLineGap=12,
        )
        if lines is None:
            skew_angles.append(90.0)
            continue
        angles = []
        for line in lines[:, 0]:
            x1, y1, x2, y2 = (int(value) for value in line)
            angle = degrees(atan2(y2 - y1, x2 - x1))
            if -20 <= angle <= 20:
                angles.append(angle)
        skew_angles.append(float(np.median(angles)) if angles else 90.0)
    return min(variances), max(abs(angle) for angle in skew_angles)
