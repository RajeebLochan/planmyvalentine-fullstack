from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import MemoryImage, User


@receiver(post_delete, sender=MemoryImage)
def delete_memory_image_file(sender, instance, **kwargs):
    if instance.image:
        storage = instance.image.storage
        name = instance.image.name
        transaction.on_commit(lambda: storage.delete(name))


@receiver(post_delete, sender=User)
def delete_avatar_file(sender, instance, **kwargs):
    if instance.avatar:
        storage = instance.avatar.storage
        name = instance.avatar.name
        transaction.on_commit(lambda: storage.delete(name))
