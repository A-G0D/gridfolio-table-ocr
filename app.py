"""Loopback-only, stateless workbench server."""

import base64
import io
import threading

import cv2
import numpy as np
from flask import Flask, Response, jsonify, request
from PIL import Image, ImageOps

from pipeline import analyze
from samples import SAMPLES, form
from schedules import schedule

app = Flask(__name__, static_url_path="/static")
app.config.update(
    MAX_CONTENT_LENGTH=8 * 1024 * 1024, TRUSTED_HOSTS=["127.0.0.1", "localhost", "::1"]
)
slot = threading.BoundedSemaphore(1)


@app.after_request
def headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def home():
    return app.send_static_file("index.html")


def decode(data):
    try:
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as im:
            if (
                min(im.size) < 100
                or max(im.size) > 5000
                or im.width * im.height > 8_000_000
            ):
                raise ValueError("Use 100–5000 pixels per side, up to 8 megapixels.")
            if getattr(im, "n_frames", 1) != 1:
                raise ValueError("Use a single-frame image.")
            oriented = ImageOps.exif_transpose(im)
            rgba = oriented.convert("RGBA")
            white = Image.new("L", rgba.size, 255)
            white.paste(rgba.convert("L"), mask=rgba.getchannel("A"))
            return np.asarray(white)
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Cannot read this file. Choose a valid PNG or JPEG.") from exc


def png(gray):
    return cv2.imencode(".png", gray, [cv2.IMWRITE_PNG_COMPRESSION, 2])[1].tobytes()


@app.get("/samples/<name>.png")
def sample(name):
    if name not in SAMPLES and name != "rotation":
        return jsonify(error="Unknown sample."), 404
    try:
        if name == "rotation":
            page, _, _ = schedule(44, "workshop", True, -3.7, 0)
        else:
            page, _, _ = form(*SAMPLES[name], report=name == "report")
    except OSError:
        return jsonify(
            error="Install DejaVu Sans, Sans Bold and Sans Mono for samples."
        ), 503
    return Response(png(page), mimetype="image/png")


@app.errorhandler(413)
def too_large(error):
    return jsonify(error="Choose an image of 8 MiB or less."), 413


@app.post("/analyze")
def process():
    if request.mimetype not in ("image/png", "image/jpeg"):
        return jsonify(error="Choose a PNG or JPEG image."), 415
    if not slot.acquire(blocking=False):
        return jsonify(error="Another scan is running. Try again shortly."), 429
    try:
        gray = decode(request.get_data())
        page, result = analyze(
            gray,
            deskew=request.args.get("deskew") != "0",
            ocr=request.args.get("ocr") != "0",
        )
        result["image"] = (
            "data:image/png;base64," + base64.b64encode(png(page)).decode()
        )
        return jsonify(result)
    except ValueError as exc:
        return jsonify(error=str(exc)), 422
    except cv2.error:
        return jsonify(error="Image processing failed. Try a smaller crop."), 422
    finally:
        slot.release()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False, threaded=True)
