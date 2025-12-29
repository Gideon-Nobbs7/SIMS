import random
from datetime import datetime

from django.db import models


class UniqueIDModelMixin(models.Model):
    id = models.BigIntegerField(unique=True, editable=False, primary_key=True, null=False)

    class Meta:
        abstract = True
    

    def generate_unique_id(self):
        year = datetime.now().year
        ModelClass = self.__class__
        while True:
            rand = random.randint(1000, 9999)
            unique_id = int(f'{year}{rand}')
            if not ModelClass.objects.filter(id=unique_id).exists():
                return unique_id
    
    def save(self, *args, **kwargs):
        if not self.id:
            self.id = self.generate_unique_id()
        super().save(*args, **kwargs)