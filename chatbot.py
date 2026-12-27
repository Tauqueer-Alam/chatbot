import hashlib
import json
import os
import secrets
import uuid

import psycopg
from dotenv import load_dotenv
from flask import Flask, Response, abort, jsonify, make_response, request
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100_000
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def db():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=12,
                           prepare_threshold=None)


def setup():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chatbot_turns (
                id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                owner_hash text NOT NULL,
                chat_id uuid NOT NULL,
                question text NOT NULL,
                answer text NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        conn.execute("""CREATE INDEX IF NOT EXISTS chatbot_history
                        ON chatbot_turns(owner_hash, chat_id, id)""")


def owner():
    token = request.cookies.get("chat_key")
    if not token:
        abort(401)
    return hashlib.sha256(token.encode()).hexdigest()


@app.after_request
def private(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    return response


@app.get("/")
def index():
    response = make_response(app.send_static_file("index.html"))
    if not request.cookies.get("chat_key"):
        response.set_cookie("chat_key", secrets.token_urlsafe(32), httponly=True,
                            secure=request.is_secure, samesite="Strict", max_age=31536000)
    return response


@app.get("/api/chats")
def chats():
    with db() as conn:
        rows = conn.execute("""
            SELECT DISTINCT ON (chat_id) chat_id, left(question, 64),
                   max(id) OVER (PARTITION BY chat_id) AS latest
            FROM chatbot_turns WHERE owner_hash = %s ORDER BY chat_id, id
        """, (owner(),)).fetchall()
    return jsonify([dict(id=cid, title=q) for cid, q, _ in
                    sorted(rows, key=lambda row: -row[2])])


def history(key, cid):
    with db() as conn:
        return conn.execute("""SELECT question, answer FROM chatbot_turns
                               WHERE owner_hash=%s AND chat_id=%s ORDER BY id""",
                            (key, cid)).fetchall()


@app.get("/api/chats/<uuid:cid>")
def conversation(cid):
    return jsonify(history(owner(), cid) or abort(404))


def generate(messages):
    model = ChatGoogleGenerativeAI(model=MODEL,
                                   api_key=os.getenv("GOOGLE_API_KEY") or os.getenv("google_api_key"))
    for chunk in model.stream(messages):
        if chunk.text:
            yield chunk.text


def event(**data):
    return json.dumps(data) + "\n"


@app.post("/api/chat")
def chat():
    key = owner()
    body = request.get_json()
    if not isinstance(body, dict) or not isinstance(body.get("message"), str):
        abort(400)
    question = body["message"].strip()
    if not question or len(question) > 12000 or "\x00" in question:
        abort(400)
    try:
        cid = uuid.UUID(str(body["id"])) if body.get("id") else uuid.uuid4()
    except ValueError:
        abort(400)
    turns = history(key, cid) if body.get("id") else []
    if body.get("id") and not turns:
        abort(404)
    messages = [("system", "You are a helpful AI assistant.")]
    for q, a in turns:
        messages.extend([("human", q), ("ai", a)])
    messages.append(("human", question))

    def stream():
        parts = []
        try:
            for part in generate(messages):
                parts.append(part)
                yield event(text=part)
            if not parts:
                raise ValueError("Empty reply")
        except Exception as exc:
            app.logger.warning("Gemini failed: %s", type(exc).__name__)
            yield event(error="Gemini couldn't reply. Check your model, API key and quota.")
            return
        try:
            with db() as conn:
                conn.execute("""INSERT INTO chatbot_turns(owner_hash, chat_id, question, answer)
                                VALUES (%s,%s,%s,%s)""", (key, cid, question, "".join(parts)))
        except psycopg.Error:
            yield event(error="Couldn't save this exchange to Neon.")
            return
        yield event(id=str(cid))

    return Response(stream(), mimetype="application/x-ndjson")


if __name__ == "__main__":
    setup()
    app.run()

