import re
from urllib.parse import quote

from fastapi import Response

from app.services.candidate_service import PDF_CONTENT_TYPE

_UNSAFE_FILENAME_CHARS = re.compile(r'[^A-Za-z0-9._ -]')


def _content_disposition(filename: str | None, fallback: str = "resume.pdf") -> str:
    """Build an inline Content-Disposition header that can't be broken out of.

    The plain `filename=` value is reduced to a safe ASCII subset (no quotes, backslashes, control
    characters or newlines); the original name is preserved via RFC 5987 `filename*=`.
    """
    original = (filename or "").strip() or fallback
    safe = _UNSAFE_FILENAME_CHARS.sub("_", original).strip(" .") or fallback
    return f"inline; filename=\"{safe}\"; filename*=UTF-8''{quote(original, safe='')}"


def pdf_file_response(content: bytes, filename: str | None) -> Response:
    # Always served as PDF (the stored bytes were verified as PDF on upload) with nosniff, so a
    # browser never reinterprets an uploaded file as HTML/script from the API origin.
    return Response(
        content=content,
        media_type=PDF_CONTENT_TYPE,
        headers={
            "Content-Disposition": _content_disposition(filename),
            "X-Content-Type-Options": "nosniff",
        },
    )
