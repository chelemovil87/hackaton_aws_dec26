# Imagen única de CloudPOS para AWS Lightsail Containers: la API (FastAPI) sirve también el frontend compilado.
# Se construye desde la raíz del repositorio (deploy.sh compila antes frontend/dist):
#   docker build --platform linux/amd64 -f deploy/lightsail/Dockerfile -t cloudpos-api .
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STATIC_DIR=/srv/static
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY backend/db ./db
COPY frontend/dist ./static
EXPOSE 8000
# --proxy-headers: detrás del balanceador de Lightsail, la IP real del cliente llega en X-Forwarded-For
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
