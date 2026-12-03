-- =====================================================================
-- KIPHOM — esquema de base de datos (dueño: Juan M)
-- Cómo usarlo: Supabase -> SQL Editor -> New query -> pegar todo -> Run.
-- Se puede ejecutar más de una vez sin romper nada ("if not exists").
-- Tablas según SPEC.md, sección 8.
-- =====================================================================

-- ---------------------------------------------------------------------
-- sectors: sectores ficticios del distrito de prueba.
-- Las coordenadas son del CENTRO del sector, nunca de una vivienda.
-- ---------------------------------------------------------------------
create table if not exists public.sectors (
  id          serial primary key,
  name        text not null unique,
  center_lat  double precision not null,
  center_lon  double precision not null
);

-- ---------------------------------------------------------------------
-- reviews: una fila por revisión hecha en el bot (anonimizada).
-- Sin nombre, sin teléfono, sin coordenadas: solo user_hash y sector.
-- ---------------------------------------------------------------------
create table if not exists public.reviews (
  id                 uuid primary key default gen_random_uuid(),
  created_at         timestamptz not null default now(),
  user_hash          text not null,
  sector_id          int  not null references public.sectors(id),
  element            text not null default 'column',
  is_example         boolean not null default false,
  checklist_version  text not null,
  overall            text not null check (overall in ('green', 'yellow', 'red')),
  verdicts           jsonb not null default '[]'::jsonb,
  ai_raw             jsonb not null default '{}'::jsonb,
  user_corrections   jsonb not null default '{}'::jsonb,
  measurements       jsonb not null default '[]'::jsonb
);

create index if not exists reviews_sector_id_idx  on public.reviews (sector_id);
create index if not exists reviews_created_at_idx on public.reviews (created_at);

-- ---------------------------------------------------------------------
-- alerts: alertas que detecta el panel y que el técnico valida o descarta.
-- ---------------------------------------------------------------------
create table if not exists public.alerts (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  sector_id   int  not null references public.sectors(id),
  point_id    text not null,
  n_reviews   int  not null check (n_reviews > 0),
  n_failed    int  not null check (n_failed >= 0 and n_failed <= n_reviews),
  text        text not null,
  status      text not null default 'pending'
              check (status in ('pending', 'validated', 'dismissed')),
  decided_at  timestamptz
);

-- Regla "no duplicar alertas pendientes para el mismo sector y punto",
-- garantizada también por la base de datos.
create unique index if not exists alerts_one_pending_per_point
  on public.alerts (sector_id, point_id)
  where status = 'pending';

-- ---------------------------------------------------------------------
-- decision_log: bitácora de decisiones humanas (corregir un punto,
-- validar o descartar una alerta).
-- ---------------------------------------------------------------------
create table if not exists public.decision_log (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  actor       text not null,
  action      text not null,
  entity      text not null,
  entity_id   text not null,
  payload     jsonb not null default '{}'::jsonb
);

-- =====================================================================
-- SEGURIDAD
-- 1) RLS activado y SIN políticas: con la clave pública no se ve nada.
-- 2) Permisos (GRANT) solo para service_role, que es el rol de la clave
--    secreta (sb_secret_...) que usan el bot y el panel en el servidor.
--    Desde 2026 Supabase ya no da estos permisos automáticamente en
--    proyectos nuevos; sin ellos Python recibe "permission denied".
-- =====================================================================
alter table public.sectors      enable row level security;
alter table public.reviews      enable row level security;
alter table public.alerts       enable row level security;
alter table public.decision_log enable row level security;

revoke all on public.sectors, public.reviews, public.alerts, public.decision_log
  from anon, authenticated;

grant select, insert, update, delete
  on public.sectors, public.reviews, public.alerts, public.decision_log
  to service_role;

grant usage, select on sequence public.sectors_id_seq to service_role;
