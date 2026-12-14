#!/usr/bin/env bash
# CloudPOS: levanta todo en local (PostgreSQL + Redis + API en Docker, y el frontend con pnpm).
#
#   ./dev.sh           arranca todo (Ctrl+C para el frontend)
#   ./dev.sh stop      para los contenedores
#   ./dev.sh reset     borra la base de datos local y arranca de cero
#   ./dev.sh logs      sigue los logs de la API
#   ./dev.sh demo-data genera 90 días de ventas de ejemplo en La Esquina y Burger Norte (para ver los informes)
set -euo pipefail
cd "$(dirname "$0")"

say()  { printf '\n\033[1m▶ %s\033[0m\n' "$*"; }
fail() { printf '\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "Falta '$1'. $2"; }

case "${1:-up}" in
  stop) docker compose down; echo "Contenedores parados."; exit 0 ;;
  logs) exec docker compose logs -f api ;;
  reset) say "Borrando la base de datos local"; docker compose down -v ;;
  demo-data)
    say "Generando 90 días de ventas de ejemplo en La Esquina y Burger Norte"
    docker compose up -d --build --wait api
    docker compose exec -T api python -m app.demo_data la-esquina 90 --force
    docker compose exec -T api python -m app.demo_data burger-norte 90 --force
    echo "Listo. Entra como dueno@la-esquina.demo (o dueno@burger-norte.demo, contraseña demo1234) y abre Informes."; exit 0 ;;
  up) ;;
  *) fail "Uso: ./dev.sh [up|stop|reset|logs|demo-data]" ;;
esac

need docker "Instala Docker Desktop: https://www.docker.com/products/docker-desktop"
docker info >/dev/null 2>&1 || fail "Docker no está en marcha. Abre Docker Desktop y vuelve a ejecutar."
docker compose version >/dev/null 2>&1 || fail "Falta el plugin 'docker compose'. Actualiza Docker Desktop."
need pnpm "Instálalo con: brew install pnpm"

say "Arrancando PostgreSQL y Redis"
docker compose up -d --wait db redis

# Un volumen de una versión anterior no tiene las tablas nuevas (cuentas por mesa, tickets por estación): hay que recrearlo.
# (lo último que se añadió al esquema es la tabla menu_categories: las categorías editables de la carta)
has_schema=$(docker compose exec -T db psql -U postgres -d cloudpos -tAc "select to_regclass('public.menu_categories')" | tr -d '[:space:]')
if [ -z "$has_schema" ]; then
  echo "La base de datos es de una versión anterior (le faltan tablas o columnas)."
  echo "Hay que recrearla; solo contiene datos de ejemplo."
  read -r -p "¿Borrarla y crearla de nuevo? [s/N] " ans
  case "$ans" in
    s|S|si|SI|sí) docker compose down -v; docker compose up -d --wait db redis ;;
    *) fail "Sin la base nueva la API no puede arrancar. Ejecuta './dev.sh reset' cuando quieras." ;;
  esac
fi

say "Arrancando la API"
docker compose up -d --build api
printf "Esperando a la API"
for _ in $(seq 1 60); do
  if curl -fs http://localhost:8000/api/health >/dev/null 2>&1; then ok=1; break; fi
  printf "."; sleep 1
done
echo
[ "${ok:-0}" = 1 ] || { docker compose logs --tail 40 api; fail "La API no responde. Revisa el log de arriba."; }

say "Preparando el frontend"
cd frontend
if [ ! -d node_modules ] || [ pnpm-lock.yaml -nt node_modules/.modules.yaml ]; then
  pnpm install --frozen-lockfile || { echo "Lockfile no válido para tu pnpm (o con paquetes demasiado recientes); lo regenero."; rm -f pnpm-lock.yaml; pnpm install; }
fi

lan_ip=$(ipconfig getifaddr en0 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}' || true)
cat <<MSG

  ┌─ CloudPOS en marcha ─────────────────────────────────────────
  │ Frontend   http://localhost:5173
  │ API        http://localhost:8000   (docs: /docs)
  ${lan_ip:+│ Desde el móvil/TV (misma wifi): http://$lan_ip:5173}
  │
  │ Cuentas de prueba (contraseña demo1234):
  │   dueno@la-esquina.demo   camarero@…   cocina@…   caja@…
  │   dueno@burger-norte.demo
  │
  │ Ctrl+C para el frontend · ./dev.sh stop para parar Docker
  └───────────────────────────────────────────────────────────────

MSG
trap 'echo; echo "Frontend parado. La API sigue en Docker: ./dev.sh stop para pararla."' EXIT
pnpm dev
