"""Bound uploads before the multipart parser spools them to disk."""
from fastapi import HTTPException

FILE_LIMIT = 64 * 1024 * 1024
BODY_LIMIT = FILE_LIMIT + 1024 * 1024  # Include multipart headers and form fields.


def uploaded_bytes(file):
    data = file.file.read(FILE_LIMIT+1)
    if len(data)>FILE_LIMIT:
        raise HTTPException(413,"Batas audio 64 MiB / Maximum audio size 64 MiB")
    return data
