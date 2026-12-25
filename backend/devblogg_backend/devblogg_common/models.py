# devblogg_common/models.py
import uuid
from django.db import models
from django.utils import timezone

class BaseModel(models.Model):
    """
    Base model cho tất cả các bảng:
    - Sử dụng UUID làm Primary Key (Scalability).
    - Tự động lưu thời gian tạo/sửa.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

class SoftDeleteQuerySet(models.QuerySet):
    def delete(self):
        now = timezone.now()
        count = self.filter(is_deleted=False).update(is_deleted=True, deleted_at=now, updated_at=now)
        return count, {self.model._meta.label: count}


class ActiveManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class SoftDeleteModel(BaseModel):
    """
    Hỗ trợ Soft Delete theo Business Rule 2.D và 3.B
    """
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    objects = ActiveManager()
    all_objects = SoftDeleteQuerySet.as_manager()

    def delete(self, using=None, keep_parents=False):
        if self._state.adding:
            raise ValueError("Cannot delete an unsaved object.")
        result = type(self).objects.using(using or self._state.db).filter(pk=self.pk).delete()
        self.refresh_from_db(using=using)
        return result
    

    class Meta:
        abstract = True
