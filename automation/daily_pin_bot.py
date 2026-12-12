"""
TinySketch Studio — Daily Pinterest Pin Generator & Telegram Approval Sender
Runs daily via GitHub Actions (no laptop needed!).
"""

import json
import os
import urllib.request

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
APPROVE_WEBHOOK_URL = os.environ.get("APPROVE_WEBHOOK_URL", "")
APPROVE_SECRET = os.environ.get("APPROVE_SECRET", "")
BRIDGE_PAGE_URL = os.environ.get("BRIDGE_PAGE_URL", "https://tinysketches.pages.dev")


def send_telegram_photo(image_path: str, caption: str, reply_markup: dict | None = None):
    boundary = "----TinySketchBoundary7MA4YWxkTrZu0gW"
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"

    parts = []
    def add_field(name: str, value: str):
        parts.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n"
            ).encode("utf-8")
        )

    add_field("chat_id", TELEGRAM_CHAT_ID)
    add_field("caption", caption)
    add_field("parse_mode", "HTML")
    if reply_markup:
        add_field("reply_markup", json.dumps(reply_markup))

    with open(image_path, "rb") as f:
        img_bytes = f.read()

    filename = os.path.basename(image_path)
    parts.append(
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="photo"; filename="{filename}"\r\n'
            f"Content-Type: image/png\r\n\r\n"
        ).encode("utf-8")
        + img_bytes
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    plan_path = os.path.join(base_dir, "pins", "pins_plan.json")
    state_path = os.path.join(base_dir, "automation", "state.json")

    with open(plan_path, "r", encoding="utf-8") as f:
        pins = json.load(f)

    last_day = 0
    if os.path.exists(state_path):
        with open(state_path, "r", encoding="utf-8") as f:
            last_day = json.load(f).get("last_sent_day", 0)

    next_pin = next((p for p in pins if p["day"] > last_day), pins[0])
    day = next_pin["day"]
    img_path = os.path.join(base_dir, "pins", "output", f"pin_day_{day:02d}.png")

    caption = (
        f"✏️ <b>TinySketch Studio — Day {day} Pin</b>\n\n"
        f"<b>Board:</b> {next_pin['board']}\n"
        f"<b>Title:</b> {next_pin['pin_title']}\n\n"
        f"<b>Description:</b>\n{next_pin['pin_description']}\n\n"
        f"<b>Link:</b> {BRIDGE_PAGE_URL}"
    )

    reply_markup = None
    if APPROVE_WEBHOOK_URL and APPROVE_SECRET:
        approve_url = f"{APPROVE_WEBHOOK_URL}?action=approve&day={day}&token={APPROVE_SECRET}"
        skip_url = f"{APPROVE_WEBHOOK_URL}?action=skip&day={day}&token={APPROVE_SECRET}"
        reply_markup = {
            "inline_keyboard": [[
                {"text": "✅ Approve & Post to Pinterest", "url": approve_url},
                {"text": "⏭️ Skip Today", "url": skip_url},
            ]]
        }

    result = send_telegram_photo(img_path, caption, reply_markup)
    print("Telegram sent:", result.get("ok"))

    with open(state_path, "w", encoding="utf-8") as f:
        json.dump({"last_sent_day": day}, f, indent=2)


if __name__ == "__main__":
    main()
