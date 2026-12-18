"""Gmail integration for the Arcellor Controls email classifier.

Flow:
  1. The client drops a `credentials.json` (OAuth client, Desktop app type)
     from their Google Cloud project into the project root.
  2. "Connect Gmail" runs the OAuth consent flow in the browser once and
     stores a `token.json` so future syncs need no sign-in.
  3. "Sync" pulls recent inbox messages, skips any already imported,
     classifies each with the local model, and stores it.
  4. Optionally, a Gmail label matching the predicted category is applied
     back to the message in the inbox.

Nothing here stores the user's Google password — only the OAuth token,
which the user can revoke at any time from their Google account.
"""
import os
import base64
import time

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# gmail.modify lets us read messages AND apply category labels back to the inbox.
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

_ROOT = os.path.join(os.path.dirname(__file__), "..")
CREDENTIALS_PATH = os.path.join(_ROOT, "credentials.json")
TOKEN_PATH = os.path.join(_ROOT, "token.json")

LABEL_PREFIX = "Arcellor/"


def credentials_available():
    return os.path.exists(CREDENTIALS_PATH)


def _load_creds():
    if not os.path.exists(TOKEN_PATH):
        return None
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_creds(creds)
    return creds


def _save_creds(creds):
    with open(TOKEN_PATH, "w", encoding="utf-8") as f:
        f.write(creds.to_json())


def is_connected():
    try:
        creds = _load_creds()
        return bool(creds and creds.valid)
    except Exception:
        return False


def _service():
    creds = _load_creds()
    if not creds or not creds.valid:
        raise RuntimeError("Gmail is not connected.")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def get_status():
    """Return connection state for the Settings UI."""
    status = {
        "has_credentials": credentials_available(),
        "connected": False,
        "email": None,
    }
    if not status["has_credentials"]:
        return status
    try:
        if is_connected():
            profile = _service().users().getProfile(userId="me").execute()
            status["connected"] = True
            status["email"] = profile.get("emailAddress")
    except Exception:
        status["connected"] = False
    return status


def connect():
    """Run the one-time OAuth consent flow. Opens a browser on this machine."""
    if not credentials_available():
        raise FileNotFoundError(
            "credentials.json not found. Add your Google OAuth client file to the project root."
        )
    flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    _save_creds(creds)
    return True


def disconnect():
    if os.path.exists(TOKEN_PATH):
        os.remove(TOKEN_PATH)
    return True


# ---------- Message parsing ----------

def _decode_part(data):
    if not data:
        return ""
    return base64.urlsafe_b64decode(data.encode("utf-8")).decode("utf-8", errors="ignore")


def _extract_body(payload):
    """Walk the MIME tree and return the best plain-text body."""
    mime = payload.get("mimeType", "")
    body = payload.get("body", {})

    if mime == "text/plain" and body.get("data"):
        return _decode_part(body["data"])

    # Recurse into parts; prefer text/plain, fall back to text/html stripped.
    plain, html = "", ""
    for part in payload.get("parts", []) or []:
        pm = part.get("mimeType", "")
        if pm == "text/plain" and part.get("body", {}).get("data"):
            plain += _decode_part(part["body"]["data"])
        elif pm == "text/html" and part.get("body", {}).get("data"):
            html += _decode_part(part["body"]["data"])
        elif pm.startswith("multipart/"):
            nested = _extract_body(part)
            if nested:
                plain += nested
    if plain.strip():
        return plain
    if html.strip():
        # Crude tag strip so the classifier sees readable text.
        import re
        return re.sub(r"<[^>]+>", " ", html)
    return ""


def _header(headers, name):
    for h in headers:
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


# ---------- Labels ----------

def _ensure_label(service, category):
    """Return the Gmail label id for a category, creating it if needed."""
    label_name = LABEL_PREFIX + category
    labels = service.users().labels().list(userId="me").execute().get("labels", [])
    for lab in labels:
        if lab["name"] == label_name:
            return lab["id"]
    created = service.users().labels().create(
        userId="me",
        body={"name": label_name, "labelListVisibility": "labelShow",
              "messageListVisibility": "show"},
    ).execute()
    return created["id"]


# ---------- Sync ----------

def fetch_and_classify(classifier, db, max_results=20, apply_labels=False, query="in:inbox"):
    """Fetch recent inbox messages, classify new ones, store them.

    Returns a summary dict: {imported, skipped, labeled, error}.
    """
    summary = {"imported": 0, "skipped": 0, "labeled": 0, "error": None}
    try:
        service = _service()
        already = db.existing_gmail_ids()

        resp = service.users().messages().list(
            userId="me", q=query, maxResults=max_results
        ).execute()
        messages = resp.get("messages", [])

        for m in messages:
            gid = m["id"]
            if gid in already:
                summary["skipped"] += 1
                continue

            full = service.users().messages().get(
                userId="me", id=gid, format="full"
            ).execute()
            payload = full.get("payload", {})
            headers = payload.get("headers", [])
            sender = _header(headers, "From")
            subject = _header(headers, "Subject")
            body = _extract_body(payload)

            start = time.perf_counter()
            result = classifier.classify(subject, body)
            elapsed_ms = (time.perf_counter() - start) * 1000
            db.insert_email(sender, subject, body, result["category"],
                            result["confidence"], elapsed_ms, gmail_id=gid, source="gmail")
            summary["imported"] += 1

            if apply_labels:
                try:
                    label_id = _ensure_label(service, result["category"])
                    service.users().messages().modify(
                        userId="me", id=gid, body={"addLabelIds": [label_id]}
                    ).execute()
                    summary["labeled"] += 1
                except HttpError:
                    pass  # labeling is best-effort; don't fail the whole sync

        return summary
    except Exception as e:
        summary["error"] = str(e)
        return summary
