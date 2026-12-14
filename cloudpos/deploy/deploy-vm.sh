#!/usr/bin/env bash
# Despliega CloudPOS en UNA maquina de AWS Lightsail (PostgreSQL + API + HTTPS con Caddy, todo en Docker).
# Pensado para cuentas donde la organizacion bloquea CloudFormation, ECS, RDS y los contenedores/BD gestionados de Lightsail.
# Usa solo: Lightsail (instancia + IP fija), S3 (para subir el codigo) y la AWS CLI. No necesita Docker en tu ordenador.
#
#   ./deploy/deploy-vm.sh                  despliega
#   ./deploy/deploy-vm.sh --no-demo-data   sin los 90 dias de ventas de ejemplo
#   AWS_REGION=us-east-1 (por defecto)     ./deploy/destroy-vm.sh lo borra todo
set -euo pipefail
cd "$(dirname "$0")/.."

say()  { printf '\n\033[1m▶ %s\033[0m\n' "$*"; }
fail() { printf '\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "Falta '$1'. $2"; }
DEMO=1; for a in "$@"; do case "$a" in --no-demo-data) DEMO=0 ;; *) fail "Opcion desconocida: $a" ;; esac; done

export AWS_REGION="${AWS_REGION:-us-east-1}" AWS_DEFAULT_REGION="${AWS_REGION:-us-east-1}" AWS_PAGER=""
NAME="${INSTANCE_NAME:-cloudpos-vm}"; IPNAME="$NAME-ip"
STATE=deploy/.state; mkdir -p "$STATE"; chmod 700 "$STATE"
LS() { aws lightsail "$@" --region "$AWS_REGION"; }

say "Comprobando herramientas y credenciales (region $AWS_REGION)"
need aws "Instala la AWS CLI v2."; need node "Instala Node 20 o superior."; need pnpm "brew install pnpm"
need python3 "Instala Python 3."; need curl "Instala curl."; need tar "Instala tar."
ACCOUNT=$(aws sts get-caller-identity --query Account --output text 2>/dev/null) || fail "Sin credenciales. Ejecuta 'aws login'."
echo "Cuenta $ACCOUNT"
LS get-instances >/dev/null 2>&1 || fail "Esta cuenta no puede usar Lightsail en $AWS_REGION."
if LS get-instance --instance-name "$NAME" >/dev/null 2>&1; then
  fail "Ya existe la instancia $NAME. Para recrearla desde cero: ./deploy/destroy-vm.sh  (se pierden los datos)."
fi

# Secretos generados una vez (deploy/.state esta en .gitignore)
SECRETS="$STATE/vm-secrets.env"
if [ ! -f "$SECRETS" ]; then
  python3 - > "$SECRETS" <<'PY'
import secrets, string
a = string.ascii_letters + string.digits
g = lambda n: "".join(secrets.choice(a) for _ in range(n))
print("POSTGRES_PASSWORD=" + g(32)); print("APP_DB_PASSWORD=" + g(32)); print("JWT_SECRET=" + g(64))
PY
  chmod 600 "$SECRETS"
fi
. "$SECRETS"

say "Compilando el frontend"
( cd frontend && { pnpm install --frozen-lockfile >/dev/null 2>&1 || { rm -f pnpm-lock.yaml; pnpm install; }; } && VITE_API_URL=/ VITE_DEMO=1 pnpm build )

say "Empaquetando el codigo"
PKG="$STATE/cloudpos.tar.gz"
tar --exclude='__pycache__' --exclude='.pytest_cache' --exclude='tests' -czf "$PKG" \
  backend/requirements.txt backend/app backend/db frontend/dist deploy/lightsail deploy/vm
ls -lh "$PKG" | awk '{print "Paquete: " $5}'

say "Subiendo el paquete a S3"
BUCKET="cloudpos-deploy-$ACCOUNT"
aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null || aws s3api create-bucket --bucket "$BUCKET" --region "$AWS_REGION" >/dev/null
aws s3 cp "$PKG" "s3://$BUCKET/cloudpos.tar.gz" --only-show-errors
URL=$(aws s3 presign "s3://$BUCKET/cloudpos.tar.gz" --expires-in 3600)

say "Reservando IP fija"
LS get-static-ip --static-ip-name "$IPNAME" >/dev/null 2>&1 || LS allocate-static-ip --static-ip-name "$IPNAME" >/dev/null
IP=$(LS get-static-ip --static-ip-name "$IPNAME" --query staticIp.ipAddress --output text)
DOMAIN="${IP//./-}.sslip.io"
echo "IP $IP · dominio $DOMAIN (sslip.io resuelve la IP y permite el certificado HTTPS)"

INIT_ARGS="--demo-data"; [ "$DEMO" = 1 ] || INIT_ARGS=""
UD="$STATE/user-data.sh"
cat > "$UD" <<UDEOF
#!/bin/bash
exec > /var/log/cloudpos-setup.log 2>&1
set -ex
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y docker.io docker-compose-v2 curl
systemctl enable --now docker
mkdir -p /opt/cloudpos && cd /opt/cloudpos
curl -fsSL "$URL" -o pkg.tar.gz
tar xzf pkg.tar.gz && rm pkg.tar.gz
cat > deploy/vm/.env <<ENVEOF
DOMAIN=$DOMAIN
POSTGRES_PASSWORD=$POSTGRES_PASSWORD
APP_DB_PASSWORD=$APP_DB_PASSWORD
JWT_SECRET=$JWT_SECRET
INIT_ARGS=$INIT_ARGS
ENVEOF
chmod 600 deploy/vm/.env
cd deploy/vm && docker compose up -d --build
echo SETUP-OK
UDEOF

say "Creando la maquina (Ubuntu 24.04)"
BUNDLE=$(LS get-bundles --output json | python3 -c '
import json, sys
b = [x for x in json.load(sys.stdin)["bundles"] if x.get("ramSizeInGb", 0) >= 2 and "LINUX_UNIX" in x.get("supportedPlatforms", []) and x.get("isActive", True)]
print(min(b, key=lambda x: x["price"])["bundleId"])')
echo "Plan $BUNDLE"
LS create-instances --instance-names "$NAME" --availability-zone "${AWS_REGION}a" --blueprint-id ubuntu_24_04 \
  --bundle-id "$BUNDLE" --user-data "file://$UD" >/dev/null
for i in $(seq 1 30); do
  st=$(LS get-instance-state --instance-name "$NAME" --query state.name --output text 2>/dev/null || echo pending)
  [ "$st" = running ] && break; sleep 5
done
LS attach-static-ip --static-ip-name "$IPNAME" --instance-name "$NAME" >/dev/null
LS open-instance-public-ports --instance-name "$NAME" --port-info fromPort=80,toPort=80,protocol=TCP >/dev/null
LS open-instance-public-ports --instance-name "$NAME" --port-info fromPort=443,toPort=443,protocol=TCP >/dev/null
rm -f "$UD"

say "Esperando a que la aplicacion responda (instalacion y compilacion: 8-15 minutos)"
for i in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "https://$DOMAIN/api/health" 2>/dev/null || true)
  [ "$code" = 200 ] && ok=1 && break
  printf '  esperando... (%s)\n' "${code:-000}"; sleep 15
done
[ "${ok:-0}" = 1 ] || fail "No responde todavia. Puede estar terminando; prueba https://$DOMAIN en unos minutos. Registro en la maquina: /var/log/cloudpos-setup.log (consola de Lightsail -> Conectar)."

cat <<MSG

  ┌─ CloudPOS desplegado en AWS Lightsail ───────────────────────────
  │ Aplicacion   https://$DOMAIN
  │ Cuentas de prueba (contrasena demo1234):
  │   dueno@la-esquina.demo · lucia@la-esquina.demo · sergio@la-esquina.demo
  │   dueno@burger-norte.demo · carlos@burger-norte.demo
  │ Borrar todo:  ./deploy/destroy-vm.sh
  └──────────────────────────────────────────────────────────────────
MSG
