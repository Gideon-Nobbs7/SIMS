from django.apps import AppConfig


class TransportationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'transportation'

    def ready(self):
        import transportation.signals
