import os
import time
import random
from flask import Flask, jsonify, request

app = Flask(__name__)
PORT = int(os.getenv("PORT", 5001))

_fail_mode = False


@app.route("/health")
def health():
    return jsonify({"status": "healthy"}), 200


@app.route("/users", methods=["GET"])
def get_users():
    return jsonify({"users": [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]}), 200


@app.route("/products", methods=["GET"])
def get_products():
    return jsonify({"products": [{"id": 1, "name": "Widget"}, {"id": 2, "name": "Gadget"}]}), 200


@app.route("/fail", methods=["GET"])
def fail():
    """Always returns 500 — useful for testing circuit breaker."""
    return jsonify({"error": "Simulated failure"}), 500


@app.route("/slow", methods=["GET"])
def slow():
    """Simulates a slow response."""
    time.sleep(5)
    return jsonify({"message": "Slow response"}), 200


@app.route("/toggle-fail", methods=["POST"])
def toggle_fail():
    global _fail_mode
    _fail_mode = not _fail_mode
    return jsonify({"fail_mode": _fail_mode}), 200


@app.route("/<path:path>", methods=["GET", "POST", "PUT", "DELETE"])
def catch_all(path):
    if _fail_mode:
        return jsonify({"error": "Fail mode is ON"}), 500
    return jsonify({"path": path, "method": request.method, "status": "ok"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
