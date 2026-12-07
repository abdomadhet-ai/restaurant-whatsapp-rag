-- Run once in the Supabase SQL Editor. Safe to re-run.

create extension if not exists vector;

-- Businesses (one row per restaurant)
create table if not exists businesses (
  id                 bigint generated always as identity primary key,
  name               text not null,
  type               text not null default 'restaurant',
  whatsapp_number_id text unique,   -- Meta "Phone number ID", maps incoming messages to the business
  address            text,
  min_order          numeric,
  created_at         timestamptz not null default now()
);
alter table businesses add column if not exists address   text;
alter table businesses add column if not exists min_order numeric;

-- Menu: exact prices, the bot's only source for prices
create table if not exists services (
  id          bigint generated always as identity primary key,
  business_id bigint not null references businesses(id) on delete cascade,
  name        text not null,
  price       integer not null,
  stock       integer
);

-- Delivery areas and fees
create table if not exists delivery_zones (
  id          bigint generated always as identity primary key,
  business_id bigint not null references businesses(id) on delete cascade,
  area        text not null,
  fee         numeric not null,
  unique (business_id, area)
);

-- Orders
create table if not exists orders (
  id             bigint generated always as identity primary key,
  business_id    bigint not null references businesses(id) on delete cascade,
  customer_name  text,
  phone          text,
  items          jsonb,
  total          numeric,
  city           text,
  created_at     timestamptz not null default now()
);
alter table orders add column if not exists status text not null default 'new'
  check (status in ('new', 'confirmed', 'out_for_delivery', 'delivered', 'cancelled'));
alter table orders add column if not exists address        text;
alter table orders add column if not exists delivery_zone  text;
alter table orders add column if not exists delivery_fee   numeric;
alter table orders add column if not exists payment_method text
  check (payment_method in ('cash', 'visa', 'instapay'));

-- Chat history per customer
create table if not exists messages (
  id             bigint generated always as identity primary key,
  business_id    bigint not null references businesses(id) on delete cascade,
  customer_phone text not null,
  role           text not null check (role in ('user', 'assistant')),
  content        text not null,
  created_at     timestamptz not null default now()
);

-- Policies for RAG (hours, payment, cancellation...)
create table if not exists documents (
  id          bigint generated always as identity primary key,
  business_id bigint not null references businesses(id) on delete cascade,
  source      text not null,
  content     text not null,
  embedding   vector(1536) not null,  -- text-embedding-3-small
  created_at  timestamptz not null default now()
);

-- Closest policy chunks for one business, ordered by cosine similarity
create or replace function match_documents(
  query_embedding    vector(1536),
  filter_business_id bigint,
  match_count        int default 3
)
returns table (id bigint, source text, content text, similarity float)
language sql stable
as $$
  select d.id, d.source, d.content, 1 - (d.embedding <=> query_embedding) as similarity
  from documents d
  where d.business_id = filter_business_id
  order by d.embedding <=> query_embedding
  limit match_count;
$$;

-- Row Level Security with no policies: only the service_role key (backend) has access
alter table businesses     enable row level security;
alter table services       enable row level security;
alter table delivery_zones enable row level security;
alter table orders         enable row level security;
alter table messages       enable row level security;
alter table documents      enable row level security;

-- Indexes
create index if not exists services_business_id_idx       on services (business_id);
create index if not exists delivery_zones_business_id_idx on delivery_zones (business_id);
create index if not exists orders_business_id_idx         on orders (business_id);
create index if not exists documents_business_id_idx      on documents (business_id);
create index if not exists messages_chat_idx              on messages (business_id, customer_phone, created_at);
