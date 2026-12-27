# Aster

Aster is a Flask chatbot that streams Gemini replies into a browser and saves completed exchanges in Neon PostgreSQL. Open a conversation under **Recent chats** to pick up where you left off, even after restarting the server.

The frontend uses plain HTML, CSS, and JavaScript. No Node.js installation or frontend build is required.

## Run locally

You'll need Python 3.12 (the version used for local testing), a [Gemini API key](https://aistudio.google.com/apikey), and a [Neon project](https://console.neon.tech/). Use a pooled PostgreSQL connection string for a database where your role can create a table and an index.

### 1. Install the dependencies

In Windows PowerShell, run the following commands.

```powershell
git clone https://github.com/Tauqueer-Alam/chatbot.git
cd chatbot
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python` in the remaining commands.

### 2. Configure credentials

Create a file named `.env` beside `chatbot.py`. Replace the first two values with your API key and the full connection string from Neon, including its SSL settings.

```dotenv
GOOGLE_API_KEY=your_gemini_api_key
DATABASE_URL=your_pooled_neon_connection_string
GEMINI_MODEL=gemini-3.5-flash-lite
```

`GEMINI_MODEL` is optional. The example shows the default. Choose a model available to your API key. Keep `.env` private. Git ignores it by default.

### 3. Start the server

```powershell
.\.venv\Scripts\python.exe chatbot.py
```

On startup, the app creates the `chatbot_turns` table and its history index if needed. Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Press **Enter** to send or **Shift + Enter** to insert a new line. Stop the server with **Ctrl + C**.

## Try resuming a conversation

1. Send “My favorite color is green” and wait for the reply to finish.
2. Click **New chat** to start a separate conversation.
3. Refresh the page and select the first conversation under **Recent chats**.
4. Ask “What is my favorite color?” The earlier exchange is included in the request to Gemini.

## How history works

Each new conversation gets a UUID called `chat_id` on its first message. After Gemini finishes replying, Flask saves the question and answer together in one row. The first question supplies the sidebar title.

When you reopen a chat, the browser fetches its saved exchanges in order. On each follow-up, Flask reloads that conversation from PostgreSQL and sends the full history plus the new question to Gemini. Long conversations can increase token usage and eventually reach the model's context limit.

**History is tied to a browser cookie.** The browser keeps an HTTP-only `chat_key` cookie for up to one year. PostgreSQL stores its hash alongside each exchange. Clearing cookies, using another browser profile, or switching between `localhost` and `127.0.0.1` can make previous chats disappear from the sidebar. The database rows remain.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The server fails during startup | Check `DATABASE_URL`, network access to Neon, and database permissions. |
| Gemini cannot reply | Check the API key, model access, and quota. Restart the server after editing `.env`. |
| A chat is missing | Use the original browser profile and hostname. Check that cookies are enabled and the reply finished saving. |

This setup is intended for local development. Before exposing it publicly, configure a production web server, HTTPS, authentication, and request limits.
