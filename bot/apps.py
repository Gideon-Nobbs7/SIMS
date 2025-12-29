from django.apps import AppConfig


class BotConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'bot'
    verbose_name = 'BOT Clearance'

    def ready(self):
        """Import signals when app is ready"""
        import bot.signals  # noqa: F401
