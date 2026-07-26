from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/health")
def health():
    """Used by the deploy pipeline and by monitoring to confirm the app is up."""
    return jsonify(status="ok"), 200


@app.get("/")
def index():
    return jsonify(message="Full Stack Intern assignment — sample app"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
