from django.db import models


class BaseModel(models.Model):
    """Abstract model that adds created_at and updated_at timestamps"""
    id = models.BigAutoField(primary_key=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        abstract = True