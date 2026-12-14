#!/usr/bin/env bash
# Borra TODO lo creado por deploy.sh (incluida la base de datos y su contenido). Útil al terminar el concurso para no gastar créditos.
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-eu-west-1}}" AWS_DEFAULT_REGION="${AWS_REGION:-eu-west-1}"
command -v aws >/dev/null || { echo "Falta la AWS CLI" >&2; exit 1; }
ACCOUNT=$(aws sts get-caller-identity --query Account --output text) || { echo "Sin credenciales de AWS (aws login)" >&2; exit 1; }
echo "Se borrará la pila CloudPosStack de la cuenta $ACCOUNT en $AWS_REGION, con su base de datos."
read -r -p "¿Seguro? Escribe 'borrar' para continuar: " ans
[ "$ans" = borrar ] || { echo "Cancelado."; exit 1; }
[ -d deploy/.venv ] || { python3 -m venv deploy/.venv; deploy/.venv/bin/pip install -q -r deploy/cdk/requirements.txt; }
mkdir -p frontend/dist; [ -f frontend/dist/index.html ] || echo "<!doctype html>" > frontend/dist/index.html   # CDK necesita la carpeta para sintetizar
export CDK_DEFAULT_ACCOUNT="$ACCOUNT" CDK_DEFAULT_REGION="$AWS_REGION"
(cd deploy/cdk && npx --yes aws-cdk@2 --app "$PWD/../.venv/bin/python app.py" destroy CloudPosStack --force)
echo "Listo: todo borrado."
