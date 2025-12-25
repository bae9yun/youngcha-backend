from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    last_name_ko = models.CharField(max_length=30, blank=True)   # 성
    first_name_ko = models.CharField(max_length=30, blank=True)  # 이름
    nickname = models.CharField(max_length=50, unique=True, null=True, blank=True)
    profile_image = models.ImageField(upload_to='profiles/', blank=True, null=True)
    intro = models.CharField(max_length=100, blank=True, null=True)  # ★ 한줄소개

    following = models.ManyToManyField(
        'self',
        symmetrical=False,
        related_name='followers',
        blank=True,
    )
