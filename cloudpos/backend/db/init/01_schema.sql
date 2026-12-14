-- Esquema multi-inquilino: una sola base de datos, aislamiento con Row-Level Security.
-- Cada fila lleva tenant_id y PostgreSQL solo deja ver las del inquilino activo
-- (app.tenant_id, que la API fija en cada transacción).

CREATE TABLE tenants (
    id   text PRIMARY KEY,           -- slug: 'la-esquina'
    name text NOT NULL
);

-- Cuentas de usuario y a qué negocios pertenecen. No llevan RLS: son el catálogo de acceso
-- y la API siempre consulta la pertenencia antes de abrir el contexto de un negocio.
CREATE TABLE users (
    id            bigserial PRIMARY KEY,
    email         text NOT NULL,
    name          text NOT NULL,
    password_hash text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_email_idx ON users (lower(email));

CREATE TABLE memberships (
    user_id   bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tenant_id text   NOT NULL REFERENCES tenants(id),
    role      text   NOT NULL CHECK (role IN ('owner','admin','waiter','kitchen','cashier')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE dining_tables (
    id        bigserial PRIMARY KEY,
    tenant_id text NOT NULL REFERENCES tenants(id),
    name      text NOT NULL,
    position  int  NOT NULL DEFAULT 0,
    UNIQUE (tenant_id, name)
);

-- Categorías de la carta de cada negocio (editables: entrantes, tapas, cafés…).
-- `station` es la pantalla a la que van por defecto los artículos nuevos de la categoría.
CREATE TABLE menu_categories (
    tenant_id text NOT NULL REFERENCES tenants(id),
    id        text NOT NULL,
    name      text NOT NULL,
    station   text NOT NULL DEFAULT 'kitchen' CHECK (station IN ('kitchen','bar')),
    position  int  NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, name)
);

CREATE TABLE menu_items (
    tenant_id   text NOT NULL REFERENCES tenants(id),
    id          text NOT NULL,
    name        text NOT NULL,
    price_cents int  NOT NULL CHECK (price_cents >= 0),
    category    text NOT NULL,
    position    int  NOT NULL DEFAULT 0,
    active      boolean NOT NULL DEFAULT true,   -- false = agotado / fuera de carta
    station     text NOT NULL DEFAULT 'kitchen' CHECK (station IN ('kitchen','bar')),  -- a qué pantalla va el ticket
    -- IVA español (el precio ya lo incluye). 10 % por defecto: comida y bebida servidas en el local.
    vat_percent smallint NOT NULL DEFAULT 10 CHECK (vat_percent IN (0,4,10,21)),
    PRIMARY KEY (tenant_id, id),
    -- una categoría con artículos no se puede borrar
    FOREIGN KEY (tenant_id, category) REFERENCES menu_categories (tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE order_counters (
    tenant_id   text PRIMARY KEY REFERENCES tenants(id),
    last_number int  NOT NULL DEFAULT 0
);

-- Cuenta de una mesa: se abre con la primera ronda y sigue abierta hasta que se cobra.
-- Todas las rondas (tickets) que pida la mesa mientras tanto cuelgan de la misma cuenta.
CREATE TABLE accounts (
    id             bigserial PRIMARY KEY,
    tenant_id      text NOT NULL REFERENCES tenants(id),
    table_name     text NOT NULL,
    opened_at      timestamptz NOT NULL DEFAULT now(),
    paid_at        timestamptz,
    payment_method text CHECK (payment_method IN ('cash','card')),
    paid_by        bigint,          -- quién cobró (sin FK: el historial sobrevive a la baja de la cuenta)
    paid_by_name   text
);
CREATE INDEX accounts_paid_idx ON accounts (tenant_id, paid_at);
-- Como mucho una cuenta abierta por mesa.
CREATE UNIQUE INDEX accounts_one_open_idx ON accounts (tenant_id, table_name) WHERE paid_at IS NULL;

-- Un pedido es un ticket de UNA estación: cada ronda de la mesa se divide en un ticket de cocina
-- y otro de barra. El estado del ticket sigue el servicio; el cobro es de la cuenta.
CREATE TABLE orders (
    id             bigserial PRIMARY KEY,
    tenant_id      text NOT NULL REFERENCES tenants(id),
    account_id     bigint NOT NULL REFERENCES accounts(id),
    number         int  NOT NULL,
    table_name     text NOT NULL,
    station        text NOT NULL CHECK (station IN ('kitchen','bar')),
    note           text,
    status         text NOT NULL DEFAULT 'received'
                   CHECK (status IN ('received','preparing','ready','delivered')),
    payment_method text CHECK (payment_method IN ('cash','card')),
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    paid_at        timestamptz,
    -- Trazabilidad para los informes: quién y cuándo en cada paso. Los nombres se copian para
    -- conservar el historial aunque la cuenta del empleado se elimine.
    created_by        bigint,
    created_by_name   text,
    preparing_at      timestamptz,
    ready_at          timestamptz,
    ready_by          bigint,
    ready_by_name     text,
    delivered_at      timestamptz,
    delivered_by      bigint,
    delivered_by_name text,
    UNIQUE (tenant_id, number)
);
CREATE INDEX orders_tenant_status_idx ON orders (tenant_id, status, created_at);
CREATE INDEX orders_account_idx ON orders (account_id);

CREATE TABLE order_lines (
    id          bigserial PRIMARY KEY,
    tenant_id   text   NOT NULL REFERENCES tenants(id),
    order_id    bigint NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    item_id     text   NOT NULL,
    name        text   NOT NULL,          -- copia del nombre y precio en el momento del pedido
    price_cents int    NOT NULL,
    vat_percent smallint NOT NULL DEFAULT 10 CHECK (vat_percent IN (0,4,10,21)),  -- tipo vigente al vender: cambiarlo después no toca las ventas pasadas
    qty         int    NOT NULL CHECK (qty > 0)
);
CREATE INDEX order_lines_order_idx ON order_lines (order_id);

-- Registro de empleados: cada fila es un tramo en una zona. Tramo abierto (ended_at NULL) = está ahí ahora.
-- user_name se copia para conservar el historial aunque la cuenta se elimine (user_id pasa a NULL).
CREATE TABLE shifts (
    id         bigserial PRIMARY KEY,
    tenant_id  text   NOT NULL REFERENCES tenants(id),
    user_id    bigint REFERENCES users(id) ON DELETE SET NULL,
    user_name  text   NOT NULL,
    area       text   NOT NULL CHECK (area IN ('floor','kitchen','bar','cashier','break')),
    started_at timestamptz NOT NULL DEFAULT now(),
    ended_at   timestamptz,
    set_by     bigint REFERENCES users(id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX shifts_one_open_idx ON shifts (tenant_id, user_id) WHERE ended_at IS NULL;
CREATE INDEX shifts_tenant_started_idx ON shifts (tenant_id, started_at);

-- Row-Level Security: sin app.tenant_id no se ve ninguna fila.
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['dining_tables','menu_categories','menu_items','order_counters','accounts','orders','order_lines','shifts']
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
        EXECUTE format(
            'CREATE POLICY tenant_isolation ON %I
               USING (tenant_id = current_setting(''app.tenant_id'', true))
               WITH CHECK (tenant_id = current_setting(''app.tenant_id'', true))', t);
    END LOOP;
END $$;

-- Rol de la aplicación: NO es superusuario ni propietario, así que RLS siempre le afecta.
CREATE ROLE cloudpos_app LOGIN PASSWORD 'cloudpos_app';
GRANT SELECT, INSERT ON tenants TO cloudpos_app;
GRANT UPDATE (name) ON tenants TO cloudpos_app;
GRANT SELECT, INSERT, DELETE ON users, memberships TO cloudpos_app;
GRANT UPDATE (role) ON memberships TO cloudpos_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON dining_tables, menu_categories, menu_items, order_counters, accounts, orders, order_lines TO cloudpos_app;
GRANT SELECT, INSERT, UPDATE ON shifts TO cloudpos_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO cloudpos_app;
