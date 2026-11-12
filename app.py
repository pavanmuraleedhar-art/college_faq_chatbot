import os
import re

import pymysql
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from google import genai

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATHS = [
    os.path.join(BASE_DIR, ".env"),
    os.path.join(BASE_DIR, ".env", ".env"),
]

for env_path in ENV_PATHS:
    if os.path.exists(env_path):
        load_dotenv(env_path)
        break

app = Flask(__name__)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "college_faq"),
    "autocommit": True,
    "cursorclass": pymysql.cursors.DictCursor,
}


def get_db_connection():
    return pymysql.connect(**DB_CONFIG)


def init_db():
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_message TEXT NOT NULL,
                    ai_response TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS faqs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    question VARCHAR(500) NOT NULL,
                    answer TEXT NOT NULL,
                    category VARCHAR(100) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        connection.close()
        app.logger.info("Database initialized successfully.")
    except Exception as exc:
        app.logger.warning("Database is not available during startup: %s", exc)


def find_faq_answer(message):
    if not message:
        return None

    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", message.lower())
    keywords = [word for word in cleaned.split() if len(word) > 2]
    if not keywords:
        return None

    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            conditions = []
            params = []
            for keyword in keywords[:8]:
                conditions.append("LOWER(question) LIKE %s")
                params.append(f"%{keyword}%")

            if not conditions:
                connection.close()
                return None

            query = f"SELECT question, answer FROM faqs WHERE {' OR '.join(conditions)} LIMIT 10"
            cursor.execute(query, params)
            rows = cursor.fetchall()
        connection.close()
    except Exception as exc:
        app.logger.warning("FAQ lookup failed: %s", exc)
        return None

    if not rows:
        return None

    best_match = None
    best_score = -1

    for row in rows:
        question = (row.get("question") or "").lower()
        answer = row.get("answer") or ""
        score = 0
        for keyword in keywords:
            if keyword in question:
                score += 3
            if keyword in (answer or "").lower():
                score += 1
        if score > best_score:
            best_score = score
            best_match = answer

    return best_match


def build_fallback_response(message):
    return (
        "AI service is temporarily unavailable right now. "
        "Please try again in a moment. In the meantime, you can ask about admissions, fees, courses, scholarships, or campus life."
    )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()

    if not message:
        return jsonify({"error": "Message is required."}), 400

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    ai_response = find_faq_answer(message)

    if ai_response is None and gemini_api_key:
        try:
            client = genai.Client(api_key=gemini_api_key)
            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=message,
            )

            ai_response = getattr(response, "text", None)
            if ai_response is None:
                if hasattr(response, "candidates") and response.candidates:
                    candidate = response.candidates[0]
                    content = getattr(candidate, "content", None)
                    parts = getattr(content, "parts", None) or []
                    if parts:
                        ai_response = getattr(parts[0], "text", None) or str(parts[0])
                if ai_response is None:
                    ai_response = str(response)
        except Exception as exc:
            app.logger.exception("Gemini request failed")
            ai_response = build_fallback_response(message)
    elif ai_response is None:
        ai_response = build_fallback_response(message)

    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO chat_history (user_message, ai_response) VALUES (%s, %s)",
                (message, ai_response),
            )
        connection.close()
    except Exception as exc:
        app.logger.exception("Database save failed")

    return jsonify({"response": ai_response})


@app.route("/api/history", methods=["GET"])
def history():
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, user_message, ai_response, created_at FROM chat_history ORDER BY created_at DESC LIMIT 20"
            )
            records = cursor.fetchall()
        connection.close()
    except Exception as exc:
        app.logger.exception("Failed to fetch chat history")
        return jsonify({"history": []})

    return jsonify({"history": list(reversed(records))})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5001, debug=True)
