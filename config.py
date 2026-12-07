"""Central configuration: models, RAG settings, secrets, and fixed replies."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# override=True so .env always wins over stale variables in the shell
load_dotenv(BASE_DIR / ".env", override=True)

# Models
MODEL = "gpt-5.4-mini"
EMBED_MODEL = "text-embedding-3-small"  # 1536 dimensions, must match documents.embedding
REASONING_EFFORT = "low"
MAX_OUTPUT_TOKENS = 800  # includes reasoning tokens

# RAG
MATCH_COUNT = 3         # chunks returned per search
MIN_SIMILARITY = 0.3    # chunks below this score are ignored
MAX_HISTORY = 10        # past messages sent to the model
MAX_TOOL_ROUNDS = 4     # max tool calls per customer message

# Knowledge source
POLICIES_FILE = BASE_DIR / "policies.txt"
SOURCE_NAME = "policies.txt"

# Secrets
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")              # service_role key, backend only
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")          # Meta access token
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN")  # any secret word you choose
WHATSAPP_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")  # optional: verifies webhook signatures
GRAPH_API_VERSION = os.getenv("GRAPH_API_VERSION", "v23.0")

# Used by ingest.py and chat.py. The webhook finds the business from the WhatsApp number.
BUSINESS_ID = int(os.getenv("BUSINESS_ID", "5"))

# Fixed replies (Egyptian Arabic, shown to customers)
NO_ANSWER_REPLY = "للأسف معنديش المعلومة دي، ممكن تكلّم المطعم مباشرةً 🙏"
ERROR_REPLY = "حصلت مشكلة، جرّب تاني كمان شوية 🙏"
NOT_TEXT_REPLY = "معلش، أنا بفهم الرسايل المكتوبة بس ✍️"
