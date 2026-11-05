from django.db import models


class AppendOnlyModel(models.Model):
    """Rows are written once and never changed; they disappear only with their device."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs) -> None:
        if not self._state.adding:
            raise ValueError(f"{type(self).__name__} is append-only")
        super().save(*args, **kwargs)
