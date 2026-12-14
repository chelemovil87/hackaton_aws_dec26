# CloudPOS: backend

API en FastAPI con PostgreSQL (multi-inquilino con Row-Level Security) y Redis para el tiempo real.

```
repo/
├── frontend/            (el proyecto React)
├── backend/             (este directorio)
└── docker-compose.yml
```

## Cómo funciona el servicio en mesa

- Cada mesa tiene **una cuenta abierta** (`accounts`, índice único parcial: como mucho una abierta por mesa). Se abre con la primera ronda y **solo se cierra al cobrar**, nunca al entregar: la mesa puede seguir pidiendo bebida o comida cuando quiera.
- Cada ronda se **divide por estación** (`menu_items.station`: `kitchen` o `bar`; las bebidas van a barra por defecto y se puede cambiar artículo a artículo desde administración). Cada parte es un ticket (`orders`) con su propio número y su propio estado (recibido → en preparación → listo → entregado), así cocina y barra trabajan por separado.
- Si dos camareros piden a la vez en una mesa libre, `INSERT … ON CONFLICT DO NOTHING` + bloqueo de la fila garantizan una sola cuenta (hay un test de concurrencia).
- El arqueo cuenta **cuentas** cobradas, no tickets.
- **Trazabilidad para los informes**: cada ticket guarda quién lo tomó (`created_by`), quién lo dejó listo (`ready_by`) y quién lo entregó (`delivered_by`), con la hora de cada paso (`preparing_at`, `ready_at`, `delivered_at`); la cuenta guarda quién cobró (`paid_by`). Los nombres se copian al registro, así el historial sobrevive aunque se dé de baja al empleado.

## Informes

Un informe cubre las **cuentas cobradas** dentro del periodo (por fecha de cobro) y se calcula en la zona horaria del navegador. Incluye ventas, ticket medio, tiempo en mesa, comparación con el periodo anterior de igual duración, productos (más/menos vendidos, categorías), camareros (quién vendió, quién sirvió, tiempo en servir, ventas por hora fichada), caja, cocina y barra (espera, preparación, % de tickets retrasados), mesas y horas fichadas. Solo propietario y administradores; un negocio nunca ve datos de otro (RLS). El CSV usa `;` y coma decimal para abrirse bien en Excel en español.

Para ver los informes con datos: `./dev.sh demo-data` (o `python -m app.demo_data [negocio] 90 --force`) genera 90 días de ventas inventadas para La Esquina y Burger Norte. No se ejecuta en producción.
- Tras actualizar desde una versión anterior hay que recrear la base (`./dev.sh reset`): cambia el esquema.

## Arrancar con Docker

```bash
docker compose up --build
```

- API: http://localhost:8000 · documentación interactiva: http://localhost:8000/docs
- PostgreSQL en el 5433 de tu equipo (cámbialo con `DB_PORT`); Redis solo dentro de la red de Docker, sin puerto publicado.
- La primera vez, Postgres ejecuta `backend/db/init/` (esquema, RLS, rol de la app y dos negocios de ejemplo). Si ya tenías un volumen de la versión anterior (sin usuarios), empieza de cero: `docker compose down -v`.
- Cuentas de prueba (contraseña `demo1234`): cada negocio tiene propietario (`dueno@`), caja (`caja@`), 2 cocineros y 4 camareros con correo personal. La Esquina: `sergio@`, `ana@`, `lucia@`, `marcos@`, `paula@`, `javier@` + `la-esquina.demo`. Burger Norte: `david@`, `laura@`, `carlos@`, `elena@`, `pablo@`, `sofia@` + `burger-norte.demo`. Están definidas en `app/demo.py`.

Sin Docker: levanta PostgreSQL con esos scripts, define `DATABASE_URL` (y `REDIS_URL`, opcional) y ejecuta
`pip install -r requirements.txt && uvicorn app.main:app --reload`.
Sin `REDIS_URL` los eventos solo se reparten dentro de la misma instancia, suficiente para desarrollar.

## Acceso, roles y API

Todo requiere `Authorization: Bearer <token>` salvo el registro y el login. El token (JWT, 7 días por defecto) lo devuelven `register` y `login`. Las contraseñas se guardan con argon2 y el login tiene límite de intentos (8 fallos por correo e IP en 5 minutos → 429).

| Ruta | Quién | Qué hace |
|---|---|---|
| `POST /api/auth/register` | público | Crea un negocio nuevo con su propietario (mesas y carta de ejemplo) |
| `POST /api/auth/login` · `GET /api/auth/me` | público · sesión | Acceso · datos de la cuenta y sus negocios con su rol |
| `GET /api/health` | público | Estado del servicio |

Rutas de un negocio, bajo `/api/t/{negocio}` (un negocio ajeno o inexistente responde 403 igual, para no revelar qué negocios existen):

| Ruta | Roles | Qué hace |
|---|---|---|
| `GET /config`, `GET /orders` | todos | Nombre, mesas y carta activa (con la estación de cada artículo) · tickets de cuentas abiertas y de las últimas 24 h |
| `POST /orders` | propietario, admin, camarero, caja | Envía una **ronda** `{table, lines:[{itemId, qty}], note}` y devuelve una lista: un ticket de cocina y/o uno de barra, según la estación de cada artículo. Se añade a la cuenta abierta de la mesa (o la abre). Precios siempre de la carta |
| `POST /orders/{n}/status` | `preparing`/`ready`: propietario, admin, cocina · `delivered`: propietario, admin, camarero, caja | Avanza un paso; saltarse pasos da 409 |
| `GET /reports?from&to&tz` · `GET /reports/sales.csv?from&to&tz` | propietario, admin | Informe completo del periodo (ventas por día/hora/día de la semana, productos, camareros, caja, cocina y barra, mesas, horas fichadas, comparación con el periodo anterior) · exportación CSV de cada línea vendida para la gestoría |
| `POST /accounts/{id}/pay` · `GET /summary` | propietario, admin, caja | Cobra y cierra la **cuenta de la mesa** (todas sus rondas; `cash`/`card`) · arqueo por cuentas |
| `/admin/categories` (GET, POST, PATCH `/{id}`, DELETE `/{id}`, PUT `/order`) | propietario, admin | Categorías de la carta: alta, renombrar, estación por defecto, orden; no se borra una con artículos |
| `/admin/menu` (GET, POST, PATCH `/{id}`, DELETE `/{id}`) | propietario, admin | Carta: alta, edición, disponible/agotado, borrado |
| `/admin/tables` (GET, POST, DELETE `/{id}`) | propietario, admin | Mesas |
| `/admin/staff` (GET, POST, PATCH `/{id}`, DELETE `/{id}`) | propietario, admin | Equipo. Un administrador no crea ni toca administradores ni al propietario |
| `GET /presence` · `POST /presence/me` | todos | Tablero de equipo (quién está en sala, cocina, caja, descanso o fuera y desde cuándo) · fichar uno mismo `{area: floor\|kitchen\|cashier\|break\|out}` |
| `POST /admin/presence/{user_id}` | propietario, admin | Mover o sacar a otra persona |
| `GET /admin/attendance?days=14` | propietario, admin | Historial de fichajes (tramos con inicio y fin) |
| `PATCH /admin/settings` | propietario, admin | Nombre del negocio |

El registro de empleados guarda tramos (`shifts`): al cambiar de zona se cierra el anterior y se abre otro; `out` solo cierra. Si se da de baja a alguien, su tramo abierto se cierra y el historial se conserva con su nombre. Es un registro interno de presencia; si necesitas cumplir un registro de jornada legal, consulta los requisitos de tu país.

Los JSON usan los mismos nombres, céntimos y milisegundos que `frontend/src/lib/types.ts`. Documentación interactiva en `/docs`.

### WebSocket `/ws/t/{negocio}`

1. Tras conectar, el **primer mensaje** debe ser `{"type":"auth","token":"<JWT>"}` (el token no va en la URL para que no quede en los registros de acceso). Sin él en 10 s o con un token inválido se cierra con el código 4401; si el usuario no pertenece al negocio, 4403.
2. Llega `{"type":"snapshot","orders":[...]}` y después `order.created` / `order.updated` con `{"order":{...}}`.
3. El cliente envía el texto `ping` cada ~25 s y recibe `pong`.

Al reconectar, el snapshot reemplaza el estado; al mezclar eventos conviene quedarse con el pedido de `updatedAt` más reciente.

## Cómo se aísla cada negocio

- Todas las tablas operativas tienen `tenant_id` y una política RLS: `tenant_id = current_setting('app.tenant_id')`.
- En cada petición la API ejecuta `set_config('app.tenant_id', <negocio>, true)`, válido solo dentro de esa transacción.
- La API se conecta con el rol `cloudpos_app`, que no es superusuario ni propietario, así que PostgreSQL le aplica siempre las políticas (hay además `FORCE ROW LEVEL SECURITY`). Aunque un endpoint olvidara filtrar, la base de datos no entregaría filas de otro negocio.
- Encima de eso, cada petición comprueba que el usuario pertenece al negocio de la URL y que su rol permite la acción.
- `tests/test_api.py::test_rls_en_la_base_de_datos` lo comprueba directamente contra la base.

## Tiempo real con varias instancias

Cada cambio se publica en Redis (`cloudpos:tenant:{negocio}`) y cada instancia reenvía el evento a sus WebSockets. Un pedido creado en una instancia llega a la pantalla de cocina conectada a otra.

## Pruebas

```bash
docker compose up -d db redis
pip install -r requirements-dev.txt
pytest
```

Las pruebas necesitan `DEMO_USERS=1` y crean datos, así que conviene ejecutarlas sobre una base de desarrollo recién inicializada.

## Despliegue en AWS (resumen)

- **RDS for PostgreSQL**: ejecuta los scripts de `db/init/` con el usuario administrador y cambia la contraseña del rol `cloudpos_app`.
- **ElastiCache for Redis** para `REDIS_URL`.
- **ECS Fargate** con la imagen de `backend/Dockerfile`, detrás de un **ALB** (admite WebSocket; sube el *idle timeout* por encima de 60 s o mantén el `ping` cada 25 s).
- Variables de entorno: `DATABASE_URL`, `REDIS_URL`, `CORS_ORIGINS` (la URL de Amplify), `JWT_SECRET`, `ENVIRONMENT=production` y `DEMO_USERS=0`. Guarda las credenciales en Secrets Manager, no en el repositorio.

## Seguridad: qué hay y qué falta

Hay: contraseñas con argon2, JWT, roles, aislamiento por negocio (comprobación en la API más RLS en la base) y límite de intentos de login.
Falta antes de un uso real: el límite de intentos es por instancia (con varias habría que moverlo a Redis), no hay recuperación de contraseña por correo, ni cierre de sesión en el servidor (el token vale hasta caducar) ni verificación del correo. Una cuenta pertenece a un solo negocio, y las cuentas del personal las crea el administrador con contraseña inicial.

En producción define `ENVIRONMENT=production` y `JWT_SECRET` (mínimo 32 caracteres; la app no arranca sin él), y `DEMO_USERS=0`.


## IVA

Cada artículo de la carta tiene su tipo de IVA (0, 4, 10 o 21 %; por defecto 10 %, hostelería en local). Los precios son PVP con IVA incluido.
Al vender, cada línea (`order_lines.vat_percent`) guarda el tipo vigente: cambiarlo después no modifica ventas pasadas.
Los informes incluyen el desglose por tipo (base imponible y cuota) y el CSV añade `IVA %`, `Base imponible` y `Cuota IVA`.
Es informativo; no sustituye a la contabilidad fiscal ni a la facturación (pendiente).
