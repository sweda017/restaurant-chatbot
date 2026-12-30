
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class CustomerBase(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(
        max_length=30,
        blank=True,
        db_index=True
    )
    email = models.EmailField(blank=True)

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.name} ({self.phone or self.email})"
