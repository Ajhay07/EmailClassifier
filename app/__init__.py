import os
import time
import email
import datetime
from email import policy
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db, classifier
from .classifier import KEYWORD_RULES
from data.seed_training_data import CATEGORIES

# On Vercel's serverless runtime there's no persistent disk for a local
# token file and no local browser to open for the Desktop OAuth flow, so
# gmail_service switches internally to a web-redirect flow backed by
# Upstash Redis there. Locally it uses the Desktop flow + token.json.
IS_SERVERLESS = bool(os.environ.get("VERCEL"))

try:
    from . import gmail_service
    GMAIL_AVAILABLE = True
except Exception:
    gmail_service = None
    GMAIL_AVAILABLE = False

# Badge accent per category: (text/dot color, soft background tint).
CATEGORY_COLORS = {
    "Product Inquiry / Quote Request": ("#c2410c", "#fdefe4"),
    "Technical Support": ("#1d4ed8", "#e7eefb"),
    "Order & Shipping": ("#047857", "#e3f4ec"),
    "Complaint / Warranty Claim": ("#b91c1c", "#fce9e9"),
    "Billing & Invoice": ("#6d28d9", "#efe9fb"),
    "Partnership / Vendor / Supplier": ("#0f766e", "#e2f1ef"),
    "Spam": ("#4b5563", "#eef0f2"),
    "Other / General": ("#475569", "#eef1f5"),
}
DEFAULT_COLOR = ("#475569", "#eef1f5")


def _relative_time(iso_str):
    if not iso_str:
        return ""
    try:
        then = datetime.datetime.fromisoformat(iso_str)
    except ValueError:
        return iso_str
    delta = datetime.datetime.utcnow() - then
    secs = int(delta.total_seconds())
    if secs < 60:
        return "just now"
    mins = secs // 60
    if mins < 60:
        return f"{mins} min ago"
    hrs = mins // 60
    if hrs < 24:
        return f"{hrs} hr ago"
    days = hrs // 24
    if days < 30:
        return f"{days} day{'s' if days != 1 else ''} ago"
    return then.strftime("%b %d, %Y")


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", "arcellor-email-classifier-dev-key")
    # Vercel terminates TLS and proxies requests as http internally; without
    # this, Flask thinks requests are http and the OAuth redirect URI won't
    # match the https one registered with Google.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
    db.init_db()

    @app.context_processor
    def inject_helpers():
        return {
            "category_color": lambda c: CATEGORY_COLORS.get(c, DEFAULT_COLOR),
            "relative_time": _relative_time,
        }

    @app.route("/")
    def index():
        selected_category = request.args.get("category", "All")
        emails = db.list_emails(selected_category)
        counts = db.counts_by_category()
        stats = db.dashboard_stats(len(CATEGORIES))
        return render_template(
            "index.html",
            active="classifier",
            topbar_title="Email Classifier",
            page_title="Email Classifier",
            emails=emails,
            categories=["All"] + CATEGORIES,
            all_categories=CATEGORIES,
            selected_category=selected_category,
            counts=counts,
            stats=stats,
        )

    @app.route("/classified")
    def classified():
        selected_category = request.args.get("category", "All")
        emails = db.list_emails(selected_category)
        stats = db.dashboard_stats(len(CATEGORIES))
        return render_template(
            "classified.html",
            active="classified",
            topbar_title="Classified Emails",
            page_title="Classified Emails",
            emails=emails,
            categories=["All"] + CATEGORIES,
            all_categories=CATEGORIES,
            selected_category=selected_category,
            stats=stats,
        )

    @app.route("/categories")
    def categories_page():
        counts = {c["category"]: c["count"] for c in db.counts_by_category()}
        cards = [
            {"name": c, "count": counts.get(c, 0), "keywords": KEYWORD_RULES.get(c, [])}
            for c in CATEGORIES
        ]
        return render_template(
            "categories.html",
            active="categories",
            topbar_title="Categories",
            page_title="Categories",
            category_cards=cards,
        )

    @app.route("/analytics")
    def analytics():
        stats = db.dashboard_stats(len(CATEGORIES))
        counts = db.counts_by_category()
        total = stats["total"] or 1
        distribution = [
            {"category": c["category"], "count": c["count"],
             "pct": round(c["count"] / total * 100, 1)}
            for c in counts
        ]
        top_category = counts[0]["category"] if counts else None
        return render_template(
            "analytics.html",
            active="analytics",
            topbar_title="Analytics",
            page_title="Analytics",
            stats=stats,
            distribution=distribution,
            top_category=top_category,
        )

    @app.route("/settings")
    def settings():
        stats = db.dashboard_stats(len(CATEGORIES))
        if GMAIL_AVAILABLE:
            gmail_status = gmail_service.get_status()
        else:
            gmail_status = {"has_credentials": False, "connected": False, "email": None}
        return render_template(
            "settings.html",
            active="settings",
            topbar_title="Settings",
            page_title="Settings",
            stats=stats,
            gmail=gmail_status,
            gmail_available=GMAIL_AVAILABLE,
            is_serverless=IS_SERVERLESS,
        )

    @app.route("/gmail/connect", methods=["POST"])
    def gmail_connect():
        if not GMAIL_AVAILABLE:
            flash("Gmail libraries are not installed on the server.", "error")
            return redirect(url_for("settings"))
        if not gmail_service.credentials_available():
            if IS_SERVERLESS:
                flash("Gmail isn't configured on this deployment yet. Add GOOGLE_CLIENT_ID, "
                      "GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI and an Upstash Redis store "
                      "in Vercel's project settings, then redeploy.", "error")
            else:
                flash("credentials.json not found. Add your Google OAuth client file to the "
                      "project root, then click Connect again.", "error")
            return redirect(url_for("settings"))

        if IS_SERVERLESS:
            # Web redirect flow: send the user to Google, remember the OAuth
            # state in their session so the callback can verify it.
            try:
                auth_url, state = gmail_service.build_auth_url()
                session["gmail_oauth_state"] = state
                return redirect(auth_url)
            except Exception as e:
                flash(f"Could not start Gmail sign-in: {e}", "error")
                return redirect(url_for("settings"))

        try:
            gmail_service.connect()
            flash("Gmail connected successfully. You can now sync emails.", "success")
        except Exception as e:
            flash(f"Could not connect to Gmail: {e}", "error")
        return redirect(url_for("settings"))

    @app.route("/gmail/oauth2callback")
    def gmail_oauth2callback():
        if not GMAIL_AVAILABLE or not IS_SERVERLESS:
            flash("Gmail web sign-in is not applicable here.", "error")
            return redirect(url_for("settings"))

        error = request.args.get("error")
        if error:
            flash(f"Google sign-in was cancelled or failed: {error}", "error")
            return redirect(url_for("settings"))

        expected_state = session.pop("gmail_oauth_state", None)
        returned_state = request.args.get("state")
        if not expected_state or expected_state != returned_state:
            flash("Sign-in session expired or didn't match — please click Connect Gmail again.", "error")
            return redirect(url_for("settings"))

        try:
            gmail_service.exchange_code(expected_state, request.url)
            flash("Gmail connected successfully. You can now sync emails.", "success")
        except Exception as e:
            flash(f"Could not complete Gmail sign-in: {e}", "error")
        return redirect(url_for("settings"))

    @app.route("/gmail/sync", methods=["POST"])
    def gmail_sync():
        if not GMAIL_AVAILABLE or not gmail_service.is_connected():
            flash("Gmail is not connected.", "error")
            return redirect(url_for("settings"))
        apply_labels = request.form.get("apply_labels") == "on"
        try:
            max_results = int(request.form.get("max_results", 20))
        except ValueError:
            max_results = 20
        if IS_SERVERLESS:
            # Each message is its own Gmail API round trip; keep this well
            # under the function's time limit on serverless hosting.
            max_results = max(1, min(max_results, 15))
        summary = gmail_service.fetch_and_classify(
            classifier, db, max_results=max_results, apply_labels=apply_labels
        )
        if summary["error"]:
            flash(f"Sync failed: {summary['error']}", "error")
        else:
            msg = f"Synced: {summary['imported']} new email(s) classified, {summary['skipped']} already imported."
            if apply_labels:
                msg += f" {summary['labeled']} labeled in Gmail."
            flash(msg, "success")
        return redirect(url_for("settings"))

    @app.route("/gmail/disconnect", methods=["POST"])
    def gmail_disconnect():
        if GMAIL_AVAILABLE:
            gmail_service.disconnect()
            flash("Gmail disconnected. The stored token was removed.", "success")
        return redirect(url_for("settings"))

    @app.route("/classify", methods=["POST"])
    def classify_email():
        sender = request.form.get("sender", "").strip()
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()

        if not body and not subject:
            flash("Please paste an email subject/body, or upload a .eml/.txt file.", "error")
            return redirect(url_for("index"))

        start = time.perf_counter()
        result = classifier.classify(subject, body)
        elapsed_ms = (time.perf_counter() - start) * 1000
        db.insert_email(sender, subject, body, result["category"], result["confidence"], elapsed_ms)
        flash(f'Classified as "{result["category"]}" ({round(result["confidence"] * 100)}% confidence).', "success")
        return redirect(url_for("index"))

    @app.route("/upload", methods=["POST"])
    def upload_email():
        file = request.files.get("email_file")
        if not file or file.filename == "":
            flash("No file selected.", "error")
            return redirect(url_for("index"))

        filename = file.filename
        raw_bytes = file.read()

        sender, subject, body = "", "", ""
        if filename.lower().endswith(".eml"):
            msg = email.message_from_bytes(raw_bytes, policy=policy.default)
            sender = msg.get("From", "")
            subject = msg.get("Subject", "")
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_content()
                        break
            else:
                body = msg.get_content()
        else:
            # Treat as plain text: first line = subject, rest = body
            text = raw_bytes.decode("utf-8", errors="ignore")
            lines = text.splitlines()
            subject = lines[0] if lines else ""
            body = "\n".join(lines[1:]) if len(lines) > 1 else text

        start = time.perf_counter()
        result = classifier.classify(subject, body)
        elapsed_ms = (time.perf_counter() - start) * 1000
        db.insert_email(sender, subject, body, result["category"], result["confidence"], elapsed_ms)
        flash(f'"{filename}" classified as "{result["category"]}" ({round(result["confidence"] * 100)}% confidence).', "success")
        return redirect(url_for("index"))

    @app.route("/correct/<int:email_id>", methods=["POST"])
    def correct_category(email_id):
        new_category = request.form.get("category")
        if new_category:
            db.update_category(email_id, new_category)
            flash("Category updated. This correction will be used next time you retrain.", "success")
        return redirect(url_for("index"))

    @app.route("/delete/<int:email_id>", methods=["POST"])
    def delete_email(email_id):
        db.delete_email(email_id)
        flash("Email removed.", "success")
        return redirect(url_for("index"))

    @app.route("/retrain", methods=["POST"])
    def retrain():
        extra = db.get_corrected_examples()
        classifier.train_and_save(extra_examples=extra)
        classifier.reload_model()
        flash(f"Model retrained using {len(extra)} corrected example(s) plus seed data.", "success")
        return redirect(url_for("index"))

    @app.route("/api/categories")
    def api_categories():
        return jsonify(CATEGORIES)

    return app
