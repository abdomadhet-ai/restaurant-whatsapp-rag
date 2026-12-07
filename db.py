"""Supabase + OpenAI access: business data, embeddings, vector search, chat history."""

from openai import OpenAI
from supabase import Client, create_client

import config

# Clients are created lazily so modules can be imported without credentials
_openai_client = None
_supabase_client = None


def get_openai() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=config.OPENAI_API_KEY)
    return _openai_client


def get_supabase() -> Client:
    global _supabase_client
    if _supabase_client is None:
        _supabase_client = create_client(config.SUPABASE_URL, config.SUPABASE_KEY)
    return _supabase_client


# ---------- Business data (exact facts from tables) ----------

BUSINESS_COLUMNS = "id,name,type,address,min_order,whatsapp_number_id"


def _clean(business: dict | None) -> dict | None:
    if business:
        business["name"] = (business.get("name") or "").strip()
    return business


def get_business(business_id: int) -> dict | None:
    rows = get_supabase().table("businesses").select(BUSINESS_COLUMNS) \
        .eq("id", business_id).limit(1).execute().data
    return _clean(rows[0]) if rows else None


def get_business_by_whatsapp(phone_number_id: str) -> dict | None:
    """Map the WhatsApp number a message was sent to → the business that owns it."""
    rows = get_supabase().table("businesses").select(BUSINESS_COLUMNS) \
        .eq("whatsapp_number_id", phone_number_id).limit(1).execute().data
    return _clean(rows[0]) if rows else None


def get_menu(business_id: int) -> list[dict]:
    return get_supabase().table("services").select("name,price") \
        .eq("business_id", business_id).order("id").execute().data or []


def get_delivery_zones(business_id: int) -> list[dict]:
    return get_supabase().table("delivery_zones").select("area,fee") \
        .eq("business_id", business_id).order("id").execute().data or []


# ---------- Embeddings and vector search ----------

def embed(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts in a single API call."""
    response = get_openai().embeddings.create(model=config.EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


def search(query: str, business_id: int, match_count: int = config.MATCH_COUNT) -> list[dict]:
    """Return the closest policy chunks for one business, sorted by similarity."""
    response = get_supabase().rpc(
        "match_documents",
        {
            "query_embedding": embed([query])[0],
            "filter_business_id": business_id,
            "match_count": match_count,
        },
    ).execute()
    return response.data or []


# ---------- Chat history (messages table) ----------

def load_history(business_id: int, phone: str, limit: int = config.MAX_HISTORY) -> list[dict]:
    rows = get_supabase().table("messages").select("role,content") \
        .eq("business_id", business_id).eq("customer_phone", phone) \
        .order("created_at", desc=True).order("id", desc=True) \
        .limit(limit).execute().data or []
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def save_exchange(business_id: int, phone: str, question: str, reply: str) -> None:
    get_supabase().table("messages").insert([
        {"business_id": business_id, "customer_phone": phone, "role": "user", "content": question},
        {"business_id": business_id, "customer_phone": phone, "role": "assistant", "content": reply},
    ]).execute()
