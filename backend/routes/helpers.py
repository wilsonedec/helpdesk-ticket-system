"""Small helpers shared by all the route files, so none of them repeats the same code."""
from datetime import datetime

from flask import Response, request, send_file

from ..settings import UPLOAD_MAX_BYTES
from ..tools.reports import rows_to_csv, rows_to_pdf


def json_body():
    """The JSON the page sent, or an empty dictionary when there is none."""
    return request.get_json(silent=True) or {}


def int_arg(name, default):
    """A number from the address (?page=2). A missing or bad value gives `default`."""
    try:
        return int(request.args.get(name, default))
    except (TypeError, ValueError):
        return default


def uploaded_bytes():
    """The bytes of the uploaded picture. One byte more than allowed is read, so a file that is too big is noticed."""
    file = request.files.get("file")
    return file.read(UPLOAD_MAX_BYTES + 1) if file else b""


def picture_response(path, mimetype):
    """Send a picture. The browser may keep it for a day, because the ?v= in the address changes when the picture changes."""
    response = send_file(path, mimetype=mimetype)
    response.headers["Cache-Control"] = "private, max-age=86400"
    return response


def export_response(title, noun, rows, headers, pdf_weights, file_stem, exported_by):
    """A download of `rows` as CSV, or as PDF when the page asked for it (?format=pdf)."""
    if request.args.get("format") == "pdf":
        subtitle = f"{len(rows)} {noun}. Exported by {exported_by} on {datetime.now():%Y-%m-%d %H:%M}."
        return _attachment(rows_to_pdf(title, subtitle, headers, rows, pdf_weights), "application/pdf", f"{file_stem}.pdf")
    return _attachment(rows_to_csv(headers, rows), "text/csv", f"{file_stem}.csv")


def _attachment(data, mimetype, filename):
    return Response(data, mimetype=mimetype, headers={"Content-Disposition": f"attachment; filename={filename}"})
