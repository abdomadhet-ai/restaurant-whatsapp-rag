"""
WhatsApp webhook server.

  GET  /webhook   Meta checks the webhook once (verify token)
  POST /webhook   Meta sends every incoming message here

Run:  uvicorn app:app --port 8000
"""

import hashlib
import hmac
import json
import traceback
from collections import deque

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

import config
from answer import answer
from db import get_business_by_whatsapp, load_history, save_exchange
from whatsapp import send_text

app = FastAPI()

# Meta may deliver the same message more than once; remember recent ids
_seen_ids: deque[str] = deque(maxlen=1000)


@app.get("/webhook")
def verify(request: Request):
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == config.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(params.get("hub.challenge", ""))
    raise HTTPException(status_code=403, detail="Verification failed")


def _valid_signature(body: bytes, header: str | None) -> bool:
    """Check Meta's signature when WHATSAPP_APP_SECRET is set."""
    if not config.WHATSAPP_APP_SECRET:
        return True
    expected = "sha256=" + hmac.new(config.WHATSAPP_APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header or "")


@app.post("/webhook")
async def receive(request: Request, background: BackgroundTasks):
    body = await request.body()
    if not _valid_signature(body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=403, detail="Bad signature")

    data = json.loads(body or b"{}")
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            phone_number_id = value.get("metadata", {}).get("phone_number_id")
            for message in value.get("messages", []):
                # Answer in the background so Meta gets its 200 right away
                background.add_task(handle_message, phone_number_id, message)

    return {"ok": True}


def handle_message(phone_number_id: str, message: dict) -> None:
    if message.get("id") in _seen_ids:
        return
    _seen_ids.append(message.get("id"))

    customer = message.get("from")
    business = get_business_by_whatsapp(phone_number_id)
    if not business:
        print(f"No business linked to WhatsApp number {phone_number_id}")
        return

    try:
        if message.get("type") != "text":
            send_text(phone_number_id, customer, config.NOT_TEXT_REPLY)
            return

        question = message["text"]["body"]
        history = load_history(business["id"], customer)
        reply, tool_log = answer(question, history, business)

        print(f"\n[{business['name']}] {customer}: {question}")
        for t in tool_log:
            print(f"   tool: {t['tool']} {t['query']}")
        print(f"   reply: {reply}")

        save_exchange(business["id"], customer, question, reply)
        send_text(phone_number_id, customer, reply)
    except Exception:
        traceback.print_exc()
        try:
            send_text(phone_number_id, customer, config.ERROR_REPLY)
        except Exception:
            traceback.print_exc()
