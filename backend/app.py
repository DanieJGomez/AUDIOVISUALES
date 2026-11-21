import os

from flask import Flask, jsonify


app = Flask(__name__)


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "message": "Backend activo"})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
    )
