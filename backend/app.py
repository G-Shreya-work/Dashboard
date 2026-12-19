from flask import Flask, jsonify

from backend.data import load_usage


app = Flask(__name__)


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/api/usage")
def usage():
    try:
        return jsonify(load_usage())
    except (OSError, ValueError) as error:
        app.logger.exception("Unable to load service usage data")
        return jsonify({"error": str(error)}), 500