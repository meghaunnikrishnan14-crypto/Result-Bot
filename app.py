from pathlib import Path

from flask import Flask, jsonify, render_template, request

from rag_engine import RagEngine


app = Flask(__name__)
BASE_DIR = Path(__file__).resolve().parent

rag_engine = None
initialization_error = None

try:
    rag_engine = RagEngine(BASE_DIR / "student_marks.csv")
except (FileNotFoundError, RuntimeError, ConnectionError) as exc:
    initialization_error = str(exc)


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    question = data.get("question")

    if not isinstance(question, str) or not question.strip():
        return jsonify({"error": "Please enter a question."}), 400

    if rag_engine is None:
        message = initialization_error or "The chatbot is not available."
        return jsonify({"error": message}), 503

    try:
        answer = rag_engine.answer(question)
        return jsonify({"answer": answer})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except ConnectionError:
        return jsonify({"error": "The AI service is temporarily unavailable. Please try again."}), 503


@app.get("/health")
def health():
    if rag_engine is None:
        return jsonify({"status": "unavailable", "reason": initialization_error}), 503
    return jsonify({"status": "online", "records": len(rag_engine.documents)})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
