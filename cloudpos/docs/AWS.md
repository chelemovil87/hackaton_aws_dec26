> **Nota de despliegue real:** la cuenta del hackathon limita las regiones con una política de la organización; CloudFormation solo está permitido en **eu-north-1 (Estocolmo)**. El despliegue completo descrito abajo corre ahí con `AWS_REGION=eu-north-1 ./deploy/deploy-cdk.sh`. Las variantes de Lightsail (final del documento) se prepararon como plan de reserva.

# CloudPOS en AWS

CloudPOS se despliega en **AWS Lightsail** con un solo comando. La cuenta del hackathon tiene una política de organización (SCP) que bloquea CloudFormation, ECS, RDS, ElastiCache y otros; los servicios que sí permite son Lightsail (en `us-east-1`), S3, CloudFront, IAM y CloudWatch Logs. La arquitectura está diseñada alrededor de eso.

```mermaid
flowchart LR
  U[Móvil · tablet · TV · caja] -->|HTTPS + WSS| LB[Lightsail Containers<br/>endpoint HTTPS gestionado]
  LB --> API[Contenedor cloudpos<br/>FastAPI + frontend React]
  API -->|TLS · usuario cloudpos_app<br/>Row-Level Security| DB[(Lightsail Database<br/>PostgreSQL)]
  API -.logs.-> CW[Registros del contenedor]
```

## Servicios usados

| Servicio | Para qué |
|---|---|
| **Lightsail Containers** | Ejecuta la imagen única (API FastAPI + front compilado). Aporta HTTPS con certificado, balanceador, health check `/api/health`, despliegues sin corte y WebSocket para las pantallas en tiempo real. |
| **Lightsail Database (PostgreSQL)** | Base de datos gestionada con copias automáticas. El aislamiento entre negocios se hace en la propia base con **Row-Level Security** (`tenant_id`), no solo en el código. |
| **AWS CLI + lightsailctl** | Todo el despliegue es código: `deploy/deploy.sh` crea, sube la imagen y publica. Sin consola. |
| **IAM** (opcional) | Rol OIDC para desplegar desde GitHub Actions sin claves guardadas (`deploy/github-oidc.yaml`). |

## Cómo funciona

1. `pnpm build` genera el front con `VITE_API_URL=/` (mismo origen: HTTP y WebSocket van al mismo dominio).
2. Se construye una imagen `linux/amd64`: FastAPI + `STATIC_DIR` con el front. La API sirve `/api`, `/ws` y el resto de rutas devuelven `index.html` (SPA).
3. `python -m app.db_init` (dentro de esa misma imagen, ejecutado con Docker desde tu ordenador) crea el esquema, el rol de aplicación sin privilegios, las políticas RLS y los datos de ejemplo. Es idempotente.
4. `aws lightsail push-container-image` sube la imagen y `create-container-service-deployment` la publica con las variables de entorno (contraseña de la BD y secreto JWT generados al azar y guardados en `deploy/.state`, ignorado por git).

## Seguridad

- Cada petición lleva el `tenant_id` del token; la API se conecta con un rol **sin** `BYPASSRLS` y la base rechaza leer o escribir datos de otro negocio aunque el código fallara.
- Contraseñas con hash, límite de intentos de login, secreto JWT de 64 caracteres, HTTPS en todo el recorrido del usuario.
- La base de datos se crea en modo público para poder inicializarla desde tu ordenador y que la alcance el contenedor; está protegida por contraseña aleatoria de 32 caracteres y TLS. En producción real se pondría en modo privado y se inicializaría desde un contenedor.

## Desplegar

Requisitos: AWS CLI v2 con sesión (`aws login`), `brew install aws/tap/lightsailctl`, Docker en marcha, Node, pnpm y Python 3.

```bash
./deploy/deploy.sh                   # primera vez: 15-20 min (la base de datos tarda en crearse)
./deploy/deploy.sh --no-demo-data    # sin los 90 días de ventas de ejemplo
AWS_REGION=us-west-2 ./deploy/deploy.sh
./deploy/destroy.sh                  # borra todo
```

Volver a ejecutarlo publica una nueva versión (tarda 3-5 minutos). Desde GitHub: *Actions → Desplegar en AWS → Run workflow* (requiere el rol de `deploy/github-oidc.yaml` y el secreto `AWS_DEPLOY_ROLE_ARN`).

## Limitaciones conocidas

- Un solo contenedor (`micro`, escala 1): el tiempo real usa un hub en memoria. Para varios nodos haría falta Redis.
- Lightsail no ofrece Redis ni Secrets Manager; los secretos viajan como variables de entorno del servicio.
- Alternativa «completa» (CloudFront + S3 + ALB + ECS Fargate + RDS + ElastiCache + Secrets Manager) en `deploy/cdk` y `deploy-cdk.sh`, para cuentas sin esa restricción.

## Variante de una sola máquina (`deploy-vm.sh`)

Si la organización también bloquea los contenedores y la base de datos gestionados de Lightsail, `./deploy/deploy-vm.sh` crea **una instancia de Lightsail** (Ubuntu 24.04) con Docker Compose: PostgreSQL 16 con volumen, la API con el front y **Caddy**, que obtiene solo el certificado HTTPS para `<ip>.sslip.io`. El código viaja por **S3** (URL firmada de una hora) y no hace falta Docker en tu ordenador. `./deploy/destroy-vm.sh` lo borra todo. Para actualizar hay que recrearla (los datos de ejemplo se regeneran).
