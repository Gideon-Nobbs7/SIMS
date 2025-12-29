import os

from dotenv import load_dotenv

load_dotenv()

# Determine environment
env = os.getenv('DJANGO_ENV', 'development')

if env == 'development':
    from .development import *

elif env == 'testing':
    from .testing import *