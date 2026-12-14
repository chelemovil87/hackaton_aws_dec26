#!/usr/bin/env bash
# Despliega CloudPOS en AWS con un solo comando (infraestructura con CDK + front + base de datos).
#
#   ./deploy/deploy-cdk.sh                  despliega (o actualiza) todo
#   ./deploy/deploy-cdk.sh --no-demo-data   igual, sin generar los 90 días de ventas de ejemplo
#   AWS_REGION=eu-north-1 ./deploy/deploy-cdk.sh   región (la de la cuenta del hackathon; por defecto eu-west-1)
#
# Requisitos: AWS CLI v2 con credenciales (aws login / aws configure sso), Docker en marcha, Node 20+, pnpm y Python 3.10+.
# Es idempotente: se puede repetir para publicar cambios del código.
set -euo pipefail
cd "$(dirname "$0")/.."

say()  { printf '\n\033[1m▶ %s\033[0m\n' "$*"; }
fail() { printf '\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "Falta '$1'. $2"; }

DEMO_DATA=1
for a in "$@"; do case "$a" in --no-demo-data) DEMO_DATA=0 ;; *) fail "Opción desconocida: $a" ;; esac; done

export AWS_REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-eu-north-1}}"
export AWS_DEFAULT_REGION="$AWS_REGION"
STACK=CloudPosStack

say "Comprobando herramientas y credenciales (región $AWS_REGION)"
need aws "Instala la AWS CLI v2: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
need docker "Instala y abre Docker Desktop (construye la imagen de la API)."
need node "Instala Node 20 o superior."
need pnpm "Instálalo con: npm i -g pnpm (o brew install pnpm)"
need python3 "Instala Python 3.10 o superior."
docker info >/dev/null 2>&1 || fail "Docker no está en marcha. Ábrelo y vuelve a ejecutar."
ACCOUNT=$(aws sts get-caller-identity --query Account --output text 2>/dev/null) \
  || fail "No hay credenciales de AWS. Ejecuta 'aws login' (o 'aws configure sso') y repite."
export CDK_DEFAULT_ACCOUNT="$ACCOUNT" CDK_DEFAULT_REGION="$AWS_REGION"
echo "Cuenta $ACCOUNT · región $AWS_REGION"

# ¿Deja esta cuenta usar CloudFormation en la región? Muchas cuentas de concurso o de empresa tienen una política de organización (SCP)
# que limita las regiones o los servicios. Un stack inexistente da "does not exist" si hay permiso y "AccessDenied" si no.
cfn_allowed() { local o; o=$(aws cloudformation describe-stacks --stack-name cloudpos-permission-probe --region "$1" 2>&1 || true); [[ "$o" == *"does not exist"* ]]; }
if ! cfn_allowed "$AWS_REGION"; then
  printf '\033[31m✗ Esta cuenta no puede usar CloudFormation en %s.\033[0m\n' "$AWS_REGION" >&2
  echo "Lo más probable es que una política de la organización de AWS (SCP) limite las regiones permitidas." >&2
  echo "Probando regiones habituales (tarda unos segundos)…" >&2
  found=""
  for r in us-east-1 us-east-2 us-west-2 sa-east-1 mx-central-1 eu-west-1 eu-south-2 eu-central-1; do
    if [ "$r" != "$AWS_REGION" ] && cfn_allowed "$r"; then echo "   ✓ $r" >&2; found=1; fi
  done
  [ -n "$found" ] && echo "Repite con una de ellas, por ejemplo:  AWS_REGION=us-east-1 ./deploy/deploy-cdk.sh" >&2 \
                  || echo "En ninguna región de la lista hay permiso: pregunta a la organización del hackathon qué región y servicios están habilitados." >&2
  exit 1
fi

say "Compilando el frontend (la API va en el mismo dominio: VITE_API_URL=/)"
(
  cd frontend
  pnpm install --frozen-lockfile >/dev/null 2>&1 || { rm -f pnpm-lock.yaml; pnpm install; }
  VITE_API_URL=/ VITE_DEMO=1 pnpm build
)

say "Preparando CDK"
[ -d deploy/.venv ] || python3 -m venv deploy/.venv
deploy/.venv/bin/pip install -q -r deploy/cdk/requirements.txt
cdk() { (cd deploy/cdk && npx --yes aws-cdk@2 --app "$PWD/../.venv/bin/python app.py" "$@"); }

boot_check=$(aws cloudformation describe-stacks --stack-name CDKToolkit 2>&1) && bootstrapped=1 || bootstrapped=0
if [ "$bootstrapped" = 0 ] && ! grep -q "does not exist" <<<"$boot_check"; then
  fail "No se pudo comprobar CDKToolkit: $boot_check"   # un error de permisos no es lo mismo que «no existe»
fi
if [ "$bootstrapped" = 0 ]; then
  say "Primera vez en esta cuenta y región: cdk bootstrap"
  cdk bootstrap "aws://$ACCOUNT/$AWS_REGION"
fi

out() { aws cloudformation describe-stacks --stack-name "$STACK" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }

# Prepara la base de datos con una tarea puntual de ECS (la base está en una red privada: no es accesible desde aquí).
init_database() {
  say "Preparando la base de datos (esquema, RLS y datos de ejemplo) con una tarea de ECS"
  local cmd='["python","-m","app.db_init","--demo-data"]'
  [ "$DEMO_DATA" = 1 ] || cmd='["python","-m","app.db_init"]'
  local cluster; cluster=$(out ClusterName)
  local task
  task=$(aws ecs run-task --cluster "$cluster" --launch-type FARGATE --task-definition "$(out InitTaskDefinition)" \
    --network-configuration "awsvpcConfiguration={subnets=[$(out AppSubnets)],securityGroups=[$(out AppSecurityGroup)],assignPublicIp=ENABLED}" \
    --overrides "{\"containerOverrides\":[{\"name\":\"init\",\"command\":$cmd}]}" \
    --query 'tasks[0].taskArn' --output text)
  [ -n "$task" ] && [ "$task" != None ] || fail "No se pudo lanzar la tarea de preparación."
  echo "Tarea: ${task##*/} (puede tardar unos minutos; los datos de ejemplo son lo más lento)"
  aws ecs wait tasks-stopped --cluster "$cluster" --tasks "$task"
  local code
  code=$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].containers[0].exitCode' --output text)
  aws logs tail "$(out InitLogGroup)" --since 30m 2>/dev/null | tail -15 || true
  [ "$code" = 0 ] || fail "La preparación de la base de datos terminó con código $code. Revisa el log de arriba."
}

if aws cloudformation describe-stacks --stack-name "$STACK" >/dev/null 2>&1; then
  say "Actualizando la infraestructura"
  cdk deploy "$STACK" --require-approval never
  init_database
else
  # Primera vez: la API necesita la base ya preparada para arrancar, así que se crea todo sin tareas de la API,
  # se prepara la base de datos y después se activan las tareas.
  say "Creando la infraestructura (RDS, Redis, ALB, CloudFront… tarda unos 15 minutos)"
  cdk deploy "$STACK" --require-approval never -c service_count=0
  init_database
  say "Arrancando la API"
  cdk deploy "$STACK" --require-approval never
fi

URL=$(out SiteUrl)
cat <<MSG

  ┌─ CloudPOS desplegado en AWS ─────────────────────────────────────
  │ Aplicación   $URL
  │ Cuentas de prueba (contraseña demo1234):
  │   dueno@la-esquina.demo · lucia@la-esquina.demo · sergio@la-esquina.demo
  │   dueno@burger-norte.demo · carlos@burger-norte.demo
  │ Logs de la API:  aws logs tail /aws/ecs/... --follow   (ver docs/AWS.md)
  │ Para borrarlo todo:  ./deploy/destroy-cdk.sh
  └──────────────────────────────────────────────────────────────────
MSG
