#!/usr/bin/env bash
# Borra la maquina de Lightsail, la IP fija y el paquete en S3 creados por deploy-vm.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION="${AWS_REGION:-us-east-1}" AWS_DEFAULT_REGION="${AWS_REGION:-us-east-1}" AWS_PAGER=""
NAME="${INSTANCE_NAME:-cloudpos-vm}"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text) || { echo "Sin credenciales" >&2; exit 1; }
read -r -p "Se borrara '$NAME' (con sus datos) en la cuenta $ACCOUNT. Escribe 'borrar': " a; [ "$a" = borrar ] || { echo Cancelado; exit 1; }
aws lightsail release-static-ip --static-ip-name "$NAME-ip" --region "$AWS_REGION" 2>/dev/null && echo "IP liberada" || true
aws lightsail delete-instance --instance-name "$NAME" --region "$AWS_REGION" 2>/dev/null && echo "Instancia borrada" || echo "(no existia)"
aws s3 rb "s3://cloudpos-deploy-$ACCOUNT" --force 2>/dev/null && echo "Bucket borrado" || true
rm -rf deploy/.state; echo Listo
