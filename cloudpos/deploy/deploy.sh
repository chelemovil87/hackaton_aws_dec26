#!/usr/bin/env bash
# Despliega CloudPOS en AWS Lightsail con un solo comando:
#   - Lightsail Containers: un contenedor con la API (FastAPI) y el frontend, con HTTPS y balanceador incluidos
#   - Lightsail Database: PostgreSQL gestionado (Row-Level Security para aislar a los negocios)
#
#   ./deploy/deploy.sh                    despliega (o actualiza) todo
#   ./deploy/deploy.sh --no-demo-data     sin generar los 90 días de ventas de ejemplo
#   AWS_REGION=us-west-2 ./deploy/deploy.sh   otra región (por defecto us-east-1)
#
# Requisitos: AWS CLI v2 con sesión iniciada, plugin lightsailctl (brew install aws/tap/lightsailctl), Docker en marcha,
# Node, pnpm y Python 3. Se puede repetir para publicar cambios. (Alternativa con ECS/RDS/CloudFront: deploy-cdk.sh.)
set -euo pipefail
cd "$(dirname "$0")/.."

say()  { printf '\n\033[1m▶ %s\033[0m\n' "$*"; }
fail() { printf '\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "Falta '$1'. $2"; }

DEMO_DATA=1
for a in "$@"; do case "$a" in --no-demo-data) DEMO_DATA=0 ;; *) fail "Opción desconocida: $a" ;; esac; done

export AWS_REGION="${AWS_REGION:-us-east-1}" AWS_DEFAULT_REGION="${AWS_REGION:-us-east-1}"
export AWS_PAGER=""
SERVICE="${SERVICE_NAME:-cloudpos}"
DB="${DB_NAME_LIGHTSAIL:-cloudpos-db}"
IMAGE_LOCAL=cloudpos-api:latest
STATE=deploy/.state
mkdir -p "$STATE" && chmod 700 "$STATE"
lsail() { aws lightsail "$@" --region "$AWS_REGION"; }
pyjson() { python3 -c "$1"; }

say "Comprobando herramientas y credenciales (región $AWS_REGION)"
need aws "Instala la AWS CLI v2."
need docker "Instala y abre Docker Desktop."
need node "Instala Node 20 o superior."
need pnpm "Instálalo con: brew install pnpm"
need python3 "Instala Python 3."
need lightsailctl "Instálalo con: brew install aws/tap/lightsailctl   (lo usa la AWS CLI para subir la imagen)"
docker info >/dev/null 2>&1 || fail "Docker no está en marcha. Ábrelo y vuelve a ejecutar."
ACCOUNT=$(aws sts get-caller-identity --query Account --output text 2>/dev/null) || fail "No hay credenciales de AWS. Ejecuta 'aws login' y repite."
echo "Cuenta $ACCOUNT · región $AWS_REGION"
perm=$(lsail get-container-services 2>&1) || { echo "$perm" >&2; fail "Esta cuenta no puede usar Lightsail en $AWS_REGION (¿política de la organización?). Prueba otra región con AWS_REGION=..."; }

# Secretos propios de la aplicación: se generan una vez y se guardan en deploy/.state (ignorado por git)
SECRETS="$STATE/secrets.env"
if [ ! -f "$SECRETS" ]; then
  python3 - > "$SECRETS" <<'PY'
import secrets, string
a = string.ascii_letters + string.digits
print("APP_DB_PASSWORD=" + "".join(secrets.choice(a) for _ in range(32)))
print("JWT_SECRET=" + "".join(secrets.choice(a) for _ in range(64)))
PY
  chmod 600 "$SECRETS"
fi
# shellcheck disable=SC1090
. "$SECRETS"

# ---------- 1. Base de datos PostgreSQL gestionada ----------
if ! lsail get-relational-database --relational-database-name "$DB" >/dev/null 2>&1; then
  say "Creando la base de datos PostgreSQL en Lightsail ($DB)"
  BLUEPRINT=$(lsail get-relational-database-blueprints --output json | pyjson '
import json, sys
b = [x for x in json.load(sys.stdin)["blueprints"] if x.get("engine") == "postgres"]
key = lambda x: tuple(int(p) if p.isdigit() else 0 for p in str(x.get("engineVersion", "0")).split("."))
print(max(b, key=key)["blueprintId"])')
  BUNDLE=$(lsail get-relational-database-bundles --output json | pyjson '
import json, sys
b = [x for x in json.load(sys.stdin)["bundles"] if x.get("ramSizeInGb", 0) >= 1 and "ha" not in x["bundleId"].split("_")]
print(min(b, key=lambda x: x["price"])["bundleId"])')
  echo "Motor $BLUEPRINT · plan $BUNDLE"
  lsail create-relational-database --relational-database-name "$DB" --relational-database-blueprint-id "$BLUEPRINT" \
    --relational-database-bundle-id "$BUNDLE" --master-database-name cloudpos --master-username cloudposadmin --publicly-accessible >/dev/null
else
  echo "La base de datos $DB ya existe."
fi

# ---------- 2. Servicio de contenedores ----------
if ! lsail get-container-services --service-name "$SERVICE" >/dev/null 2>&1; then
  say "Creando el servicio de contenedores ($SERVICE)"
  lsail create-container-service --service-name "$SERVICE" --power micro --scale 1 >/dev/null
fi

# ---------- 3. Frontend e imagen ----------
say "Compilando el frontend (la API lo sirve en el mismo dominio: VITE_API_URL=/)"
(
  cd frontend
  pnpm install --frozen-lockfile >/dev/null 2>&1 || { rm -f pnpm-lock.yaml; pnpm install; }
  VITE_API_URL=/ VITE_DEMO=1 pnpm build
)
say "Construyendo la imagen (linux/amd64, la arquitectura de Lightsail)"
docker build --platform linux/amd64 -f deploy/lightsail/Dockerfile -t "$IMAGE_LOCAL" .

# ---------- 4. Esperar a la base de datos y prepararla ----------
say "Esperando a que la base de datos esté disponible (la primera vez tarda 10-15 minutos)"
for i in $(seq 1 90); do
  st=$(lsail get-relational-database --relational-database-name "$DB" --query 'relationalDatabase.state' --output text)
  [ "$st" = available ] && break
  printf '  estado: %s\n' "$st"; sleep 20
done
[ "$st" = available ] || fail "La base de datos no llegó a estar disponible (estado: $st)."
DB_HOST=$(lsail get-relational-database --relational-database-name "$DB" --query 'relationalDatabase.masterEndpoint.address' --output text)
DB_PORT=$(lsail get-relational-database --relational-database-name "$DB" --query 'relationalDatabase.masterEndpoint.port' --output text)
ADMIN_PW=$(lsail get-relational-database-master-user-password --relational-database-name "$DB" --query masterUserPassword --output text)

say "Preparando la base de datos (esquema, RLS y datos de ejemplo)"
INIT_ARGS="--demo-data"; [ "$DEMO_DATA" = 1 ] || INIT_ARGS=""
docker run --rm --platform linux/amd64 \
  -e DB_HOST="$DB_HOST" -e DB_PORT="$DB_PORT" -e DB_NAME=cloudpos \
  -e DB_ADMIN_USER=cloudposadmin -e DB_ADMIN_PASSWORD="$ADMIN_PW" \
  -e DB_USER=cloudpos_app -e DB_PASSWORD="$APP_DB_PASSWORD" \
  "$IMAGE_LOCAL" python -m app.db_init $INIT_ARGS

# ---------- 5. Subir la imagen y desplegar ----------
say "Esperando a que el servicio de contenedores esté listo"
for i in $(seq 1 60); do
  st=$(lsail get-container-services --service-name "$SERVICE" --query 'containerServices[0].state' --output text)
  case "$st" in READY|RUNNING|DEPLOYING) break ;; esac
  printf '  estado: %s\n' "$st"; sleep 10
done

say "Subiendo la imagen a Lightsail"
lsail push-container-image --service-name "$SERVICE" --label api --image "$IMAGE_LOCAL" >/dev/null
IMAGE_REF=$(lsail get-container-images --service-name "$SERVICE" --query 'containerImages[0].image' --output text)
echo "Imagen: $IMAGE_REF"

say "Creando el despliegue"
DEPLOY_JSON="$STATE/deployment.json"
SERVICE="$SERVICE" IMAGE_REF="$IMAGE_REF" DB_HOST="$DB_HOST" DB_PORT="$DB_PORT" APP_DB_PASSWORD="$APP_DB_PASSWORD" JWT_SECRET="$JWT_SECRET" \
python3 - > "$DEPLOY_JSON" <<'PY'
import json, os
e = os.environ
print(json.dumps({
    "serviceName": e["SERVICE"],
    "containers": {"api": {
        "image": e["IMAGE_REF"],
        "environment": {
            "ENVIRONMENT": "production", "DEMO_USERS": "1", "STATIC_DIR": "/srv/static",
            "DB_HOST": e["DB_HOST"], "DB_PORT": e["DB_PORT"], "DB_NAME": "cloudpos",
            "DB_USER": "cloudpos_app", "DB_PASSWORD": e["APP_DB_PASSWORD"], "JWT_SECRET": e["JWT_SECRET"],
        },
        "ports": {"8000": "HTTP"},
    }},
    "publicEndpoint": {
        "containerName": "api", "containerPort": 8000,
        "healthCheck": {"healthyThreshold": 2, "unhealthyThreshold": 3, "timeoutSeconds": 5, "intervalSeconds": 10,
                        "path": "/api/health", "successCodes": "200"},
    },
}))
PY
chmod 600 "$DEPLOY_JSON"
lsail create-container-service-deployment --cli-input-json "file://$DEPLOY_JSON" >/dev/null
rm -f "$DEPLOY_JSON"

say "Esperando a que la nueva versión esté activa (unos minutos)"
for i in $(seq 1 90); do
  info=$(lsail get-container-services --service-name "$SERVICE" --query '[containerServices[0].state, containerServices[0].currentDeployment.state]' --output text)
  set -- $info
  if [ "${1:-}" = RUNNING ] && [ "${2:-}" = ACTIVE ]; then ok=1; break; fi
  if [ "${2:-}" = FAILED ]; then break; fi
  printf '  servicio: %s · despliegue: %s\n' "${1:-?}" "${2:-?}"; sleep 10
done
if [ "${ok:-0}" != 1 ]; then
  lsail get-container-log --service-name "$SERVICE" --container-name api --query 'logEvents[-25:].message' --output text 2>/dev/null || true
  fail "El despliegue no llegó a estar activo. Revisa el log de arriba (también: aws lightsail get-container-log ...)."
fi

URL=$(lsail get-container-services --service-name "$SERVICE" --query 'containerServices[0].url' --output text)
cat <<MSG

  ┌─ CloudPOS desplegado en AWS Lightsail ───────────────────────────
  │ Aplicación   $URL
  │ Cuentas de prueba (contraseña demo1234):
  │   dueno@la-esquina.demo · lucia@la-esquina.demo · sergio@la-esquina.demo
  │   dueno@burger-norte.demo · carlos@burger-norte.demo
  │ Logs:  aws lightsail get-container-log --service-name $SERVICE --container-name api --region $AWS_REGION
  │ Para borrarlo todo:  ./deploy/destroy.sh
  └──────────────────────────────────────────────────────────────────
MSG
