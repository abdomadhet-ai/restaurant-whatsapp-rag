"""
Load policies.txt into Supabase `documents`: one chunk per paragraph, with embeddings.
Re-running replaces the previous version, so it never duplicates.

    python ingest.py          # business from BUSINESS_ID in .env
    python ingest.py 5        # a specific business
"""

import sys

import config
from db import embed, get_business, get_supabase


def chunk(text: str) -> list[str]:
    """One chunk per paragraph (paragraphs are separated by a blank line)."""
    return [p.strip() for p in text.split("\n\n") if p.strip()]


def run_ingest(business_id: int) -> int:
    business = get_business(business_id)
    if not business:
        raise SystemExit(f"No business with id {business_id}.")

    chunks = chunk(config.POLICIES_FILE.read_text(encoding="utf-8"))
    if not chunks:
        raise SystemExit("policies.txt is empty, nothing to ingest.")

    embeddings = embed(chunks)
    supabase = get_supabase()

    supabase.table("documents").delete() \
        .eq("business_id", business_id).eq("source", config.SOURCE_NAME).execute()
    supabase.table("documents").insert([
        {"business_id": business_id, "source": config.SOURCE_NAME, "content": c, "embedding": e}
        for c, e in zip(chunks, embeddings)
    ]).execute()

    print(f"Stored {len(chunks)} chunks for {business['name']} (id {business_id})")
    return len(chunks)


if __name__ == "__main__":
    run_ingest(int(sys.argv[1]) if len(sys.argv) > 1 else config.BUSINESS_ID)
