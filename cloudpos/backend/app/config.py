import os
from dataclasses import dataclass
from urllib.parse import quote


def _database_url() -> str:
    """DATABASE_URL tal cual; si no existe, se monta con DB_HOST, DB_PORT, DB_NAME, DB_USER y DB_PASSWORD
    (así AWS pasa la clave por separado, como secreto, sin tener que componer la URL)."""
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    if os.getenv("DB_HOST"):
        user, pw = os.getenv("DB_USER", "cloudpos_app"), quote(os.getenv("DB_PASSWORD", ""), safe="")
        return f"postgresql+asyncpg://{user}:{pw}@{os.environ['DB_HOST']}:{os.getenv('DB_PORT', '5432')}/{os.getenv('DB_NAME', 'cloudpos')}"
    return "postgresql+asyncpg://cloudpos_app:cloudpos_app@localhost:5432/cloudpos"


@dataclass(frozen=True)
class Settings:
    database_url: str = _database_url()
    # Vacío = sin Redis: los eventos se reparten solo dentro de este proceso (útil para desarrollo).
    redis_url: str = os.getenv("REDIS_URL", "")
    jwt_secret: str = os.getenv("JWT_SECRET", "dev-only-secret-change-it-before-deploying-0123")
    jwt_hours: int = int(os.getenv("JWT_HOURS", "168"))
    # DEMO_USERS=1 crea cuentas de ejemplo (contraseña demo1234) para los negocios sembrados.
    demo_users: bool = os.getenv("DEMO_USERS", "") == "1"
    # Carpeta del frontend compilado; vacío = la API no sirve el front (desarrollo, o front en S3/CloudFront).
    static_dir: str = os.getenv("STATIC_DIR", "")
    cors_origins: tuple[str, ...] = tuple(
        o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()
    )


settings = Settings()


DEV_SECRET = "dev-only-secret-change-it-before-deploying-0123"
if os.getenv("ENVIRONMENT") == "production" and (settings.jwt_secret == DEV_SECRET or len(settings.jwt_secret) < 32):
    raise RuntimeError("Define JWT_SECRET (mínimo 32 caracteres) para ejecutar en producción")
