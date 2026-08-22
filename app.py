from pathlib import Path
import os
from base64 import b64encode
from io import BytesIO

import numpy as np
import tensorflow as tf
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from PIL import Image

from conjunctiva import extract_pink_conjunctiva, has_detectable_eye
from auth import authenticate, login_required

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "best_resnet50_finetuned.keras"
IMAGE_SIZE = (224, 224)
MAX_UPLOAD_BYTES = 12 * 1024 * 1024

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
model = tf.keras.models.load_model(MODEL_PATH, compile=False)


def image_quality(image: Image.Image, check_framing: bool = True) -> dict:
    rgb = image.convert("RGB")
    width, height = rgb.size
    luminance = np.asarray(rgb.convert("L"), dtype=np.float32)
    mean_light = float(luminance.mean())
    contrast = float(luminance.std())
    blur_score = float(np.var(np.diff(luminance, axis=0)))
    issues = []

    if mean_light < 55:
        issues.append("lighting too dark")
    elif mean_light > 220:
        issues.append("lighting overexposed")
    if contrast < 18:
        issues.append("lighting has too little contrast")
    if blur_score < 85:
        issues.append("photo is not sharp enough")
    if min(width, height) < 180:
        issues.append("image resolution is too low")
    if check_framing:
        ratio = width / height if height else 0
        if ratio < 0.3 or ratio > 3.2:
            issues.append("angle or framing is not suitable")

    return {
        "usable": not issues,
        "issues": issues,
        "lighting": round(min(100, max(0, mean_light / 2.2)), 1),
        "sharpness": round(min(100, max(0, blur_score / 4)), 1),
        "dimensions": {"width": width, "height": height},
    }


def predict(image: Image.Image) -> float:
    resized = image.convert("RGB").resize(IMAGE_SIZE, Image.Resampling.LANCZOS)
    array = np.asarray(resized, dtype=np.float32)
    probability = float(model.predict(array[None, ...], verbose=0)[0][0])
    return max(0.0, min(1.0, probability))


def image_data_url(image: Image.Image) -> str:
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=88)
    encoded = b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


@app.get("/")
@login_required
def index():
    return render_template("index.html")


@app.get("/login")
def login():
    if "user_id" in session:
        return redirect(url_for("index"))
    return render_template("login.html")


@app.post("/api/auth/login")
def login_api():
    user_id = request.form.get("user_id", "").strip()
    password = request.form.get("password", "")
    if not user_id or len(user_id) > 100:
        return jsonify({"error": "Enter a valid user ID."}), 400
    try:
        valid = authenticate(user_id, password)
    except Exception:
        app.logger.exception("MySQL authentication failed")
        return jsonify({"error": "Could not connect to the MySQL database."}), 503
    if not valid:
        return jsonify({"error": "Invalid user ID or password."}), 401
    session.clear()
    session["user_id"] = user_id
    return jsonify({"status": "ok", "redirect": url_for("index")})


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.post("/api/analyze")
@login_required
def analyze():
    upload = request.files.get("image")
    input_source = request.form.get("input_source", "manual upload")
    if input_source not in {"camera", "manual upload"}:
        input_source = "manual upload"
    if upload is None or not upload.filename:
        return jsonify({"error": "Please take or choose an eye photo."}), 400
    try:
        image = Image.open(upload.stream)
        image.load()
    except Exception:
        return jsonify({"error": "That file could not be read as an image."}), 400

    if not has_detectable_eye(image):
        return jsonify({
            "error": "No eye was detected. Please upload a clear photo showing an eye."
        }), 422

    extracted = extract_pink_conjunctiva(image)
    probability = predict(extracted.image)
    test_threshold = 0.65
    trust = max(0, min(100, round((1 - abs(probability - 0.5) * 0.35) * 100)))
    anemia_detected = probability < test_threshold
    needs_test = anemia_detected
    return jsonify({
        "status": "complete",
        "input_source": input_source,
        "probability": round(probability, 4),
        "anemia_likelihood": round(probability * 100, 1),
        "threshold": test_threshold,
        "anemia_detected": anemia_detected,
        "trust_score": trust,
        "needs_blood_test": needs_test,
        "quality": {"usable": True, "issues": []},
        "crop_box": extracted.box,
        "crop_method": extracted.method,
        "crop_preview": image_data_url(extracted.image),
        "message": (
            "This screen suggests getting a blood test and speaking with a clinician."
            if needs_test
            else "This screen does not strongly suggest anemia, but it cannot rule it out."
        ),
    })


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "Please choose an image smaller than 12 MB."}), 413


if __name__ == "__main__":
    ssl_context = os.getenv("CLEARSIGHT_SSL_CONTEXT", "adhoc")
    app.run(host="0.0.0.0", port=5000, debug=False, ssl_context=ssl_context)
