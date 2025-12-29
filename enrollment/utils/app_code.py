import uuid
from datetime import datetime


def generate_application_code():
    year = datetime.now().year
    uuid_code = uuid.uuid4().hex[:8].upper()
    return f"ADM-{year}-{uuid_code}"