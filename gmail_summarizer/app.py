import os
import base64
import json
from flask import Flask, redirect, request, session, url_for, render_template
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
import anthropic

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(24))

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
CLIENT_SECRETS_FILE = os.environ.get("GMAIL_CREDENTIALS_FILE", "credentials.json")


def get_flow():
    return Flow.from_client_secrets_file(
        CLIENT_SECRETS_FILE,
        scopes=SCOPES,
        redirect_uri=url_for("oauth_callback", _external=True),
    )


def credentials_to_dict(creds):
    return {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": creds.scopes,
    }


def get_email_text(msg):
    """Extract plain text from a Gmail message payload."""
    payload = msg.get("payload", {})

    def extract_parts(part):
        mime = part.get("mimeType", "")
        if mime == "text/plain":
            data = part.get("body", {}).get("data", "")
            if data:
                return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
        for subpart in part.get("parts", []):
            result = extract_parts(subpart)
            if result:
                return result
        return ""

    text = extract_parts(payload)
    if not text:
        # fallback: grab raw body data
        data = payload.get("body", {}).get("data", "")
        if data:
            text = base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
    return text.strip()


def get_header(msg, name):
    headers = msg.get("payload", {}).get("headers", [])
    for h in headers:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


@app.route("/")
def index():
    logged_in = "credentials" in session
    return render_template("index.html", logged_in=logged_in)


@app.route("/login")
def login():
    flow = get_flow()
    auth_url, state = flow.authorization_url(
        access_type="offline", include_granted_scopes="true", prompt="consent"
    )
    session["state"] = state
    return redirect(auth_url)


@app.route("/oauth_callback")
def oauth_callback():
    flow = get_flow()
    flow.fetch_token(authorization_response=request.url)
    session["credentials"] = credentials_to_dict(flow.credentials)
    return redirect(url_for("summarize"))


@app.route("/summarize")
def summarize():
    if "credentials" not in session:
        return redirect(url_for("login"))

    creds = Credentials(**session["credentials"])
    service = build("gmail", "v1", credentials=creds)

    # Fetch 10 newest messages
    results = service.users().messages().list(userId="me", maxResults=10).execute()
    messages = results.get("messages", [])

    emails = []
    for msg_ref in messages:
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=msg_ref["id"], format="full")
            .execute()
        )
        subject = get_header(msg, "Subject") or "(no subject)"
        sender = get_header(msg, "From") or "Unknown"
        date = get_header(msg, "Date") or ""
        body = get_email_text(msg)
        emails.append(
            {"subject": subject, "sender": sender, "date": date, "body": body[:3000]}
        )

    # Build prompt for Claude
    email_block = ""
    for i, e in enumerate(emails, 1):
        email_block += (
            f"Email {i}:\n"
            f"From: {e['sender']}\n"
            f"Date: {e['date']}\n"
            f"Subject: {e['subject']}\n"
            f"Body:\n{e['body']}\n\n"
        )

    prompt = (
        "You are a helpful assistant. Below are the 10 newest emails from the user's Gmail inbox. "
        "For each email, provide a concise one-to-three sentence summary covering the key information and any action required. "
        "Format your response as a numbered list matching the email numbers.\n\n"
        + email_block
    )

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=2048,
        thinking={"type": "adaptive"},
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        summary_text = stream.get_final_message().content[-1].text

    # Refresh stored credentials in case token was refreshed
    session["credentials"] = credentials_to_dict(creds)

    # Pair summaries with email metadata
    summary_lines = summary_text.strip().split("\n")
    # Build structured list pairing each email with its summary paragraph
    structured = []
    current_num = None
    current_lines = []
    for line in summary_lines:
        import re
        m = re.match(r"^(\d+)[.\)]\s*(.*)", line)
        if m:
            if current_num is not None:
                structured.append((current_num, " ".join(current_lines).strip()))
            current_num = int(m.group(1))
            current_lines = [m.group(2)]
        else:
            if current_num is not None:
                current_lines.append(line)
    if current_num is not None:
        structured.append((current_num, " ".join(current_lines).strip()))

    combined = []
    for num, summ in structured:
        idx = num - 1
        if 0 <= idx < len(emails):
            combined.append({**emails[idx], "summary": summ, "num": num})

    return render_template("summaries.html", emails=combined)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"  # dev only
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host="0.0.0.0", port=port)
