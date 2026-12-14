# AGENTS.md — CloudPOS

Guía para agentes de IA (y personas) que trabajen en este repositorio. Responde en **español** al usuario; el código, los identificadores y los commits pueden ir en inglés o español, pero respeta lo que ya haya en cada archivo.

## Qué es

TPV (punto de venta) **multi-inquilino** para hostelería, hecho para el *Hackathon AWS desde Cero* (Código Facilito + AWS). Cada negocio ve solo sus datos. Pantallas por dispositivo: móvil/tablet para camareros, caja, TV de cocina, TV de barra, TV «Para servir», equipo (turnos), administración e informes.

Reglas del hackathon que condicionan el trabajo: todo el código se escribe dentro de la ventana (11–14 dic 2026), el repositorio será público con README, hace falta demo online y un vídeo de **máximo 5 min**. Criterios: uso de AWS 35 %, impacto técnico 25 %, innovación 25 %, software funcionando y entregables 15 %. Prioriza lo que funciona y se puede enseñar sobre lo que es ambicioso.

## Estructura

```
deploy/             AWS: deploy.sh / destroy.sh (Lightsail, el que se usa), deploy/lightsail (Dockerfile), deploy-cdk.sh + deploy/cdk (alternativa ECS/RDS, bloqueada en la cuenta del hackathon), plantilla OIDC
docs/AWS.md         README de AWS: servicios usados y cómo
backend/            FastAPI + SQLAlchemy async + PostgreSQL 16 + Redis
  app/main.py         arranque y routers
  app/routers/        auth, admin, orders, team, reports, public, ws
  app/services.py     lógica compartida (to_out, resumen, estaciones)
  app/models.py       modelos; app/schemas.py: Pydantic
  app/demo_data.py    generador de ventas de ejemplo
  db/init/            01_schema.sql (esquema + RLS + permisos), 02_seed.sql
  tests/test_api.py   pruebas de API (pytest)
frontend/           React 18 + TypeScript + Vite 6 + Tailwind 3.4 + react-router 6
  src/pages/          una pantalla por archivo
  src/components/     layout, gráficos SVG propios, Logo, etc.
  src/lib/            api, auth, live (WebSocket), tvfit, roles, tipos
  src/tv.css          estilos de TV escritos a mano (ver reglas abajo)
  public/             iconos PWA, favicon, manifest
docker-compose.yml  Postgres + Redis + API; el front se lanza con pnpm
dev.sh              levanta todo en local
```

## Comandos

```bash
./dev.sh                # Postgres + Redis + API en Docker y front con pnpm (Ctrl+C para el front)
./dev.sh demo-data      # 90 días de ventas de ejemplo en «La Esquina» y «Burger Norte»
./dev.sh reset | stop | logs

# Frontend (SIEMPRE pnpm, nunca npm)
cd frontend && pnpm install && pnpm dev
pnpm exec tsc --noEmit  # comprobar tipos
pnpm build              # compilación de producción

# Backend (tests; necesitan PostgreSQL y Redis en marcha)
cd backend && pip install -r requirements-dev.txt && pytest -q
```

Cuentas de prueba (solo con `DEMO_USERS=1`, contraseña `demo1234`; definidas en `backend/app/demo.py`). Cada negocio tiene propietario (`dueno@`), caja (`caja@`), 2 cocineros y 4 camareros:
- `@la-esquina.demo`: Sergio y Ana (cocina/barra); Lucía, Marcos, Paula y Javier (sala).
- `@burger-norte.demo`: David y Laura (cocina/barra); Carlos, Elena, Pablo y Sofía (sala).
- Los tests usan los alias `camarero` y `cocina` (primer camarero y primer cocinero de cada negocio).
- `./dev.sh demo-data` genera 90 días de ventas de ejemplo en ambos negocios (carta de ~40 y ~38 artículos, con IVA).

Puertos locales: API `${API_PORT:-8000}`, Postgres `127.0.0.1:${DB_PORT:-5433}`, front 5173. Redis **no** se publica al host (evita choques con el 6379 de la máquina).

## Reglas de arquitectura que no se deben romper

**Multi-inquilino y seguridad**
- Una sola base con `tenant_id` en cada tabla y **Row-Level Security** (`FORCE RLS`). La API usa el rol `cloudpos_app` (no propietario). El tenant se fija con `set_config('app.tenant_id', …, true)`.
- Ese ajuste **se pierde tras el commit**: toda consulta que dependa de RLS va *antes* del commit (flush → consulta → commit).
- Cada endpoint de negocio valida que el usuario pertenece al tenant de la ruta y que su rol puede hacer la acción. Roles: `owner`, `admin`, `waiter`, `kitchen` («Cocina y barra»), `cashier`. Informes y administración: solo `owner`/`admin`.
- Fuera de desarrollo: `ENVIRONMENT=production`, `JWT_SECRET` ≥ 32 caracteres, `DEMO_USERS=0`. No dejes secretos en el repo.
- WebSocket: se autentica con el primer mensaje, no por URL.

**Modelo de servicio** (flujo real de bar/restaurante)
- Una **cuenta** (`accounts`) por mesa, abierta hasta que se **paga**; entregar en mesa no la cierra. Índice único parcial: una cuenta abierta por mesa.
- Cada ronda se divide en **tickets** (`orders`) por estación: `kitchen` o `bar` (las bebidas van a barra por defecto, editable por artículo). Estados: `received → preparing → ready → delivered`; no existe estado `paid` (el pago se marca con `paid_at` en la cuenta).
- Se guarda trazabilidad: quién pidió, preparó, dejó listo, entregó y cobró (alimenta los informes).

**Dinero e IVA**
- Importes en **céntimos enteros**. Los precios son PVP con **IVA incluido**.
- IVA por artículo: 0, 4, 10 o 21 % (por defecto 10 %). Cada `order_line` guarda el tipo vigente al vender; cambiarlo después no altera ventas pasadas. Base = `round(bruto*100/(100+tipo))`, cuota = bruto − base.
- Los informes son informativos; **no** hay facturación ni contabilidad fiscal todavía.

**Carta y categorías**: cada negocio define sus propias categorías (`menu_categories`: nombre, orden y estación por defecto de los artículos nuevos). Una categoría con artículos no se puede borrar. El front no debe suponer categorías fijas: salen de `tenant.categories`.

**Informes**: `GET /api/t/{t}/reports` y `/reports/sales.csv` (CSV con `;`, coma decimal y BOM). El periodo cuenta las cuentas cobradas en el rango, con la zona horaria del navegador.

## Frontend

- **Tailwind 3.4, no 4** (el CSS moderno rompe navegadores de TV antiguos). Compilación con `@vitejs/plugin-legacy` (Chrome 53+, Safari 10+, Firefox 60+). **No** actives `cssCodeSplit:false`: se pierde el CSS.
- **TV** (Cocina, Barra, Para servir): usa `src/tv.css`, escrito a mano. Solo flexbox, márgenes y `em`; nada de `grid`, `gap`, `clamp()`, `var()`, `inset`, `aspect-ratio`, `dvh`, `:focus-visible`. `src/lib/tvfit.ts` calcula columnas y tamaño de letra para que todas las comandas quepan sin scroll.
- **Accesibilidad WCAG 2.1 AA**: enlace «saltar al contenido», un `h1` por vista (`useTitle`), objetivos táctiles ≥ 44 px, `aria-pressed` en grupos de chips, foco visible doble, los gráficos llevan una tabla oculta con los mismos datos. No añadas texto sobre un color sin comprobar el contraste. Tras cambios de UI, pasa axe-core (cero violaciones) y comprueba que no hay desbordamiento horizontal a 320 px.
- **Paleta** (tokens en `tailwind.config.js`; no pongas colores sueltos en los componentes): Sandy Brown `#FC9F5B` (acción principal, con texto oscuro), Apricot Cream `#FBD1A2`, Vanilla Custard `#ECE4B7`, Pearl Aqua `#7DCFB6`, Emerald `#33CA7F`. Los pasteles no sirven como fondo con texto blanco; los tonos oscuros derivados (`khaki #143A2C`, `ink`, `brand`, `ready`) cumplen AA.
- **Logo**: nube con ticket. Fuente única en `public/icons/logo.svg` y `src/components/Logo.tsx`; los PNG se generan con `rsvg-convert`.
- Textos de interfaz en **español de España**.

## Convenciones

- Cambios de esquema: edita `backend/db/init/01_schema.sql` (y `02_seed.sql` si hace falta). No hay migraciones; en local se recrea la base (`./dev.sh reset`). `dev.sh` detecta una base antigua (comprueba lo último añadido al esquema, la tabla `menu_categories`; si añades tablas o columnas nuevas, actualiza esa comprobación).
- Toda funcionalidad de backend nueva lleva test en `tests/test_api.py` (permisos por rol, aislamiento entre negocios y caso feliz). Hoy hay 28 pruebas y deben seguir pasando.
- Antes de dar algo por terminado: tests del backend, `tsc --noEmit`, `pnpm build`, y comprobación en navegador si toca la interfaz.
- No hay `package-lock`/`pnpm-lock` en el repo a propósito (pnpm 11 rechaza paquetes demasiado recientes); `dev.sh` lo regenera si falla. `pnpm-workspace.yaml` permite el build de `esbuild` y bloquea el de `core-js`.
- Mantén los README (`backend/README.md`, `frontend/README.md`) al día cuando cambie el flujo, las pantallas o la paleta.

## Pendiente / ideas (no empezar sin que se pida)

- Despliegue en AWS: la cuenta del hackathon tiene una SCP que bloquea CloudFormation, ECS, RDS, ElastiCache, ALB, ECR y Secrets Manager; solo permite Lightsail (us-east-1), S3, CloudFront, IAM y CloudWatch Logs. Por eso `deploy/deploy.sh` usa **Lightsail Containers** (un contenedor: la API sirve también el front con `STATIC_DIR`) + **Lightsail Database PostgreSQL**, solo con AWS CLI. Escrito pero **todavía sin probar en la cuenta real**. La variante CDK (ECS/RDS/CloudFront) queda en `deploy-cdk.sh`.
- README final con diagrama de arquitectura y guion del vídeo (≤ 5 min).
- Anular o corregir una ronda, pasar una cuenta de mesa, dividir la cuenta, cierre de caja diario guardado, facturas/contabilidad fiscal, modo sin conexión.

## Límites conocidos

No se ha probado en televisores reales (solo Chrome). La PWA es instalable pero no funciona sin conexión a propósito: los datos deben ir en vivo.

## AWS

- Todo el despliegue está en `deploy/` y se documenta en `docs/AWS.md`. Mantén ese documento al día si cambian servicios o decisiones.
- Lightsail: sin Redis (`REDIS_URL` vacío, hub en memoria; escala 1). Para escalar >1 nodo habría que añadir Redis. Validar la pila CDK sin credenciales: `cd deploy/cdk && python -m venv /tmp/v && /tmp/v/bin/pip install -r requirements.txt && CDK_OUTDIR=/tmp/cdk.out CDK_DEFAULT_ACCOUNT=123456789012 AWS_REGION=eu-west-1 /tmp/v/bin/python app.py` (necesita `frontend/dist` compilado).
- La API lee `DATABASE_URL` o, si no existe, `DB_HOST`/`DB_PORT`/`DB_NAME`/`DB_USER`/`DB_PASSWORD` (así ECS inyecta la clave como secreto). `python -m app.db_init` prepara un RDS vacío (esquema + RLS + clave del rol + datos de ejemplo) y es idempotente.
- Front en AWS: se compila con `VITE_API_URL=/` (misma origen); `WS_URL` usa entonces el host actual.
- Las descripciones y comentarios de recursos de CloudFormation deben ser ASCII (los grupos de seguridad rechazan tildes).

- En la cuenta del hackathon la SCP bloquea también Lightsail Database y Containers: `deploy/deploy-vm.sh` (una instancia con docker compose + Caddy + S3 para subir el código) es la ruta de reserva. Sin probar en cuenta real.

- **Estado AWS (14 dic):** desplegado con CDK en la región **eu-north-1** (la única región permitida por la SCP de la cuenta; en las demás CloudFormation da AccessDenied): CloudFront → S3 + ALB → ECS Fargate → RDS PostgreSQL + ElastiCache. Comando: `AWS_REGION=eu-north-1 ./deploy/deploy-cdk.sh`. Las rutas Lightsail (`deploy.sh`, `deploy-vm.sh`) quedan como reserva. Para borrar: `AWS_REGION=eu-north-1 ./deploy/destroy-cdk.sh`.
