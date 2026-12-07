"""Send messages through the WhatsApp Cloud API."""

import httpx

import config


def send_text(phone_number_id: str, to: str, text: str) -> None:
    url = f"https://graph.facebook.com/{config.GRAPH_API_VERSION}/{phone_number_id}/messages"
    response = httpx.post(
        url,
        headers={"Authorization": f"Bearer {config.WHATSAPP_TOKEN}"},
        json={
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": text},
        },
        timeout=30,
    )
    if response.status_code >= 400:
        print(f"WhatsApp send failed ({response.status_code}): {response.text}")
    response.raise_for_status()
