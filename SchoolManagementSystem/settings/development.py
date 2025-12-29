from .base import *

load_dotenv(os.path.join(BASE_DIR, ".env.example"))

ENVIRONMENT = "development"
DEBUG = False
RBAC_ENABLED = False

# MIDDLEWARE.insert(7, "rbac.middleware.rbac_middleware")