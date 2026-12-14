#!/usr/bin/env bash
# Borra TODO lo creado por deploy.sh en Lightsail (contenedores y base de datos, con su contenido).
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION="${AWS_REGION:-us-east-1}" AWS_DEFAULT_REGION="${AWS_REGION:-us-east-1}" AWS_PAGER=""
SERVICE="${SERVICE_NAME:-cloudpos}"; DB="${DB_NAME_LIGHTSAIL:-cloudpos-db}"
command -v aws >/dev/null || { echo "Falta la AWS CLI" >&2; exit 1; }
ACCOUNT=$(aws sts get-caller-identity --query Account --output text) || { echo "Sin credenciales (aws login)" >&2; exit 1; }
echo "Se borrarán el servicio '$SERVICE' y la base de datos '$DB' (con todos sus datos) de la cuenta $ACCOUNT en $AWS_REGION."
read -r -p "¿Seguro? Escribe 'borrar' para continuar: " ans
[ "$ans" = borrar ] || { echo "Cancelado."; exit 1; }
aws lightsail delete-container-service --service-name "$SERVICE" --region "$AWS_REGION" && echo "Servicio borrado." || echo "(el servicio no existía)"
aws lightsail delete-relational-database --relational-database-name "$DB" --skip-final-snapshot --region "$AWS_REGION" >/dev/null && echo "Base de datos en borrado." || echo "(la base de datos no existía)"
rm -rf deploy/.state
echo "Listo."
