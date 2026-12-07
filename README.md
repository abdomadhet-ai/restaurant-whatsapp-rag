# Restaurant Assistant: Agentic RAG WhatsApp Bot

A WhatsApp bot that answers a restaurant's customers in Egyptian Arabic, using only the restaurant's own data. Prices and delivery fees come straight from database tables, and policies (hours, payment, cancellation) come from vector search, so the bot never makes up a price.

One server can serve many restaurants: each incoming message is routed to its restaurant by the WhatsApp number it was sent to.

**Stack:** Python · FastAPI · OpenAI (`gpt-5.4-mini`, `text-embedding-3-small`) · Supabase + pgvector · WhatsApp Cloud API

## How it works

**Ingestion** (`ingest.py`)

```
policies.txt → one chunk per paragraph → embeddings → Supabase `documents`
```

**Answering a message** (`app.py` → `answer.py`)

```
WhatsApp → Meta webhook → POST /webhook
  → find the restaurant by phone_number_id
  → load the customer's recent history
  → model decides which tool it needs:
      ├─ get_menu         → `services` table        (exact prices)
      ├─ get_delivery     → `delivery_zones` table  (areas, fees, minimum order)
      ├─ search_policies  → vector search in `documents`
      └─ none             → greetings and small talk
  → reply only from tool results (or a fixed "I don't know" reply)
  → save the exchange → send the reply on WhatsApp
```

### Why tables for prices and RAG for policies

| | Tables (`services`, `delivery_zones`) | RAG (`documents`) |
|---|---|---|
| Used for | Prices, fees, minimum order | Hours, payment, delivery time, cancellation |
| Answer | Exact value from a row | Closest paragraphs by meaning |
| Risk of a wrong price | None | Chunks could mix items up, so prices are kept out of it |
| Updating | Edit a row in Supabase, live instantly | Edit `policies.txt`, run `ingest.py` |

### Guardrails

- `business_id` always comes from the server (the WhatsApp number), never from the model.
- The model must answer only from tool results; otherwise it returns a fixed reply.
- Items not on the menu are reported as unavailable, never priced.
- Delivery areas are a complete list: unlisted areas get "we don't deliver there yet".
- Policy chunks below `MIN_SIMILARITY` are dropped before reaching the model.
- `MAX_TOOL_ROUNDS` caps the agent loop.
- Duplicate webhook deliveries are ignored; Meta gets its `200` immediately and the reply runs in the background.
- Optional webhook signature check with `WHATSAPP_APP_SECRET`.
- Row Level Security is enabled on every table; all secrets live in `.env`.

## Project structure

| File | Purpose |
|---|---|
| `setup.sql` | All tables, RLS, indexes, and the `match_documents` search function |
| `seed.sql` | Optional sample restaurant with menu and delivery areas |
| `config.py` | Models, thresholds, secrets, fixed replies |
| `db.py` | Supabase and OpenAI access: business data, embeddings, search, chat history |
| `ingest.py` | Loads `policies.txt` into `documents` (replaces the previous version) |
| `answer.py` | The agent: system prompt, tools, tool loop |
| `whatsapp.py` | Sends messages through the WhatsApp Cloud API |
| `app.py` | FastAPI webhook server |
| `chat.py` | Test the agent from the terminal, without WhatsApp |
| `policies.txt` | Sample restaurant policies |

## Setup

1. **Install**

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Database.** In the Supabase SQL Editor, run `setup.sql`, then optionally `seed.sql` (it returns the new restaurant's id).

3. **WhatsApp.** At [developers.facebook.com](https://developers.facebook.com), create a Business app, add WhatsApp, and open API Setup. Copy the **Phone number ID** into the restaurant's row:

   ```sql
   update businesses set whatsapp_number_id = '<phone number id>' where id = <business id>;
   ```

4. **Environment.** Copy `.env.example` to `.env` and fill it in:

   | Variable | Where to get it |
   |---|---|
   | `OPENAI_API_KEY` | platform.openai.com → API keys |
   | `SUPABASE_URL` | Project Settings → Data API → Project URL |
   | `SUPABASE_KEY` | `service_role` / secret key (backend only) |
   | `WHATSAPP_TOKEN` | Meta → WhatsApp → API Setup → access token |
   | `WHATSAPP_VERIFY_TOKEN` | Any secret word; you enter the same word in Meta's webhook settings |
   | `WHATSAPP_APP_SECRET` | Optional: Meta → App settings → Basic → App secret |
   | `BUSINESS_ID` | The restaurant's id, used by `ingest.py` and `chat.py` |

5. **Load the policies**

   ```bash
   python ingest.py
   ```

## Run

**Test in the terminal**

```bash
python chat.py            # built-in test questions
python chat.py -i         # interactive chat
python chat.py "بكام الكباب؟"
```

**Run on WhatsApp locally**

```bash
uvicorn app:app --port 8000
cloudflared tunnel --protocol http2 --url http://127.0.0.1:8000   # in a second terminal
```

In Meta → WhatsApp → Configuration, set the callback URL to `https://<tunnel>.trycloudflare.com/webhook`, use your `WHATSAPP_VERIFY_TOKEN`, then subscribe to the `messages` field. Quick tunnel URLs change on every run.

## Updating data

| Change | How | Restart needed |
|---|---|---|
| Menu item or price | Edit `services` in the Supabase Table Editor (or Import CSV) | No |
| Delivery area or fee | Edit `delivery_zones` | No |
| Address or minimum order | Edit `businesses` | No |
| Policies | Edit `policies.txt`, run `python ingest.py` | No |
| Code | Edit the file | Yes |

**Adding a restaurant:** add a row to `businesses`, its menu to `services`, its areas to `delivery_zones`, its WhatsApp number in `whatsapp_number_id`, then run `python ingest.py <business id>`. Same server, same code.

## Example

| Message | Agent action | Reply |
|---|---|---|
| السلام عليكم | no tool | وعليكم السلام، أهلاً بيك 🌷 |
| بكام الكباب؟ | `get_menu` | كباب نص كيلو بـ 250 جنيه |
| نص كيلو كفتة وطحينة وعيشتين، الحساب كام؟ | `get_menu` | 200 + 25 + 10 = 235 جنيه |
| التوصيل لمصر الجديدة بكام؟ | `get_delivery` | 30 جنيه، والحد الأدنى 150 جنيه |
| بتوصلوا المعادي؟ | `get_delivery` | لأ، التوصيل لمدينة نصر ومصر الجديدة بس |
| فاتحين لحد امتى؟ | `search_policies: مواعيد العمل` | يوميًا من 1 الظهر لحد 2 بالليل |
| بكام الشاورما؟ | `get_menu` | الشاورما مش موجودة في المنيو (no invented price) |
| مين كسب كاس العالم؟ | no tool | Declines (restaurant questions only) |

## Tuning (`config.py`)

- `MIN_SIMILARITY` (0.3): raise it if irrelevant chunks get through, lower it if known answers are missed.
- `MATCH_COUNT` (3): chunks per search.
- `MAX_TOOL_ROUNDS` (4): max tool calls per message.
- `MAX_HISTORY` (10): past messages sent to the model.
- `REASONING_EFFORT` (`low`): speed and cost vs. reasoning depth.

## Next steps

- Take orders in chat and save them to `orders`, with a notification to the restaurant
- Hand off to a human on request
- Deploy to a host with a fixed URL and a permanent System User token
- A small dashboard for owners to edit the menu and policies
- Menu search instead of sending the whole menu, for large menus
