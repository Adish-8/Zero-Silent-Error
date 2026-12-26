from io import BytesIO

import fitz
import pytest
from PIL import Image

from app.document_images import MAX_PAGES, UnsupportedDocumentType, pages_from_upload


@pytest.mark.parametrize(
    "image_format",
    ["BMP", "DDS", "GIF", "ICO", "JPEG", "PCX", "PNG", "PPM", "TGA", "TIFF", "WEBP"],
)
def test_supported_raster_formats_normalize_to_jpeg_pages(image_format):
    source = BytesIO()
    Image.new("RGB", (80, 60), "white").save(source, format=image_format)

    pages = pages_from_upload(source.getvalue(), is_pdf=False)

    assert len(pages) == 1
    assert pages[0].page_number == 1
    assert pages[0].mime_type == "image/jpeg"
    assert Image.open(BytesIO(pages[0].content)).format == "JPEG"


@pytest.mark.parametrize("image_format", ["GIF", "TIFF"])
def test_multipage_raster_documents_preserve_each_frame(image_format):
    source = BytesIO()
    frames = [Image.new("RGB", (80, 60), color) for color in ("white", "black")]
    frames[0].save(source, format=image_format, save_all=True, append_images=frames[1:])

    pages = pages_from_upload(source.getvalue(), is_pdf=False)

    assert [page.page_number for page in pages] == [1, 2]


def test_pdf_still_renders_each_page():
    document = fitz.open()
    document.new_page(width=80, height=60)
    document.new_page(width=80, height=60)
    contents = document.tobytes()
    document.close()

    pages = pages_from_upload(contents, is_pdf=True)

    assert [page.page_number for page in pages] == [1, 2]


def test_rejects_raster_documents_over_the_frame_limit():
    source = BytesIO()
    frames = [Image.new("RGB", (8, 8), "white") for _ in range(MAX_PAGES + 1)]
    frames[0].save(source, format="TIFF", save_all=True, append_images=frames[1:])

    with pytest.raises(ValueError, match="frames"):
        pages_from_upload(source.getvalue(), is_pdf=False)


def test_rejects_non_document_payload_as_unsupported():
    with pytest.raises(UnsupportedDocumentType, match="Upload a PDF"):
        pages_from_upload(b"not an image or PDF", is_pdf=False)
