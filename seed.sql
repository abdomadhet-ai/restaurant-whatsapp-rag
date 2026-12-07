-- Optional: a sample restaurant with its menu and delivery areas.
-- Run after setup.sql. Returns the new business id: put it in BUSINESS_ID in .env,
-- then run `python ingest.py` to load policies.txt for it.

with b as (
  insert into businesses (name, type, min_order)
  values ('كبابجي عبدو', 'restaurant', 150)
  returning id
),
menu as (
  insert into services (business_id, name, price)
  select b.id, m.name, m.price
  from b, (values
    ('كباب نص كيلو', 250),
    ('كفتة نص كيلو', 200),
    ('طرب نص كيلو', 220),
    ('سلطة طحينة', 25),
    ('عيش', 5)
  ) as m(name, price)
),
zones as (
  insert into delivery_zones (business_id, area, fee)
  select b.id, z.area, z.fee
  from b, (values
    ('مدينة نصر', 20),
    ('مصر الجديدة', 30)
  ) as z(area, fee)
)
select id as business_id from b;
