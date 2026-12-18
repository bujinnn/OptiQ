-- Supabase → SQL Editor дээр нэг удаа ажиллуул
create table if not exists inventory (
  item_id    text primary key,
  stock      integer not null default 0,
  lead_time  integer not null default 3,
  updated_at timestamptz default now()
);
alter table inventory enable row level security;
-- Backend нь service_role түлхүүрээр дууддаг (RLS-ийг тойрно). Түлхүүрийг frontend-д ХЭЗЭЭ Ч бүү хий.

-- Хэрэглэгчид (менежерүүд). Нөөцийн бүртгэл нь inventory.item_id = "<хэрэглэгчийн id>:<бараа>" хэлбэрээр хадгалагдана.
create table if not exists app_users (
  id         text primary key,
  email      text unique not null,
  name       text not null,
  store_name text not null,
  pw_hash    text not null,
  created_at timestamptz default now()
);
alter table app_users enable row level security;
