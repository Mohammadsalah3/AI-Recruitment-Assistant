import logging
from io import BytesIO

from pypdf import PdfReader

logger = logging.getLogger(__name__)

# A long CV is around 20k characters. Far beyond that the text is almost certainly not a CV (or is
# padded), and sending it to the LLM would cost a lot. Reject it with a clear message rather than
# silently truncating, which could drop exactly the part the reviewer needs.
MAX_RESUME_TEXT_CHARS = 60_000


class ResumeParsingError(Exception):
    """Raised when a PDF cannot be read or contains no extractable text."""


def extract_text(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(file_bytes))
        if reader.is_encrypted:
            raise ResumeParsingError("The PDF is password-protected and cannot be read.")
        num_pages = len(reader.pages)
    except ResumeParsingError:
        raise
    except Exception as exc:
        raise ResumeParsingError(f"Could not read PDF file: {exc}") from exc

    pages_text: list[str] = []
    for index in range(num_pages):
        try:
            pages_text.append(reader.pages[index].extract_text() or "")
        except Exception as exc:
            logger.warning("Failed to extract text from page %d: %s", index, exc)

    text = "\n".join(pages_text).strip()
    if not text:
        raise ResumeParsingError(
            "No extractable text found in the PDF (it may be empty, corrupted, or a scanned image without OCR)."
        )
    if len(text) > MAX_RESUME_TEXT_CHARS:
        raise ResumeParsingError(
            f"This PDF contains {len(text):,} characters of text, far more than a CV. "
            "Please upload a shorter document."
        )
    return text
