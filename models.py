from django.db import models


class Team(models.Model):
    name = models.CharField(max_length=100, null=True, blank=True)
    captain_first_name = models.CharField(max_length=100)
    captain_last_name = models.CharField(max_length=100)
    captain_phone = models.CharField(max_length=30)

    allow_free_players = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.captain_first_name} {self.captain_last_name} jamoasi"

    @property
    def team_title(self):
        return f"{self.captain_first_name} {self.captain_last_name} jamoasi"

    @property
    def captain(self):
        return self.players.filter(is_captain=True).first()

    @property
    def members(self):
        return self.players.filter(is_captain=False)

    @property
    def members_count(self):
        return self.members.count()

    @property
    def total_players(self):
        return self.players.count()


class PlayerRegistration(models.Model):
    STATUS_CHOICES = (
        ('free', 'Erkin o‘yinchi'),
        ('team', 'Jamoa bilan'),
    )

    MAJOR_CHOICES = (
        ('office', 'Office Pro'),
        ('mobile', 'Mobil dasturlash'),
        ('backend', 'Web dasturlash (Backend)'),
        ('frontend', 'Web dasturlash (Frontend)'),
    )

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)

    phone = models.CharField(
        max_length=30,
        blank=True,
    )

    major = models.CharField(
        max_length=30,
        choices=MAJOR_CHOICES,
        blank=True,
        null=True,
    )

    normalized_full_name = models.CharField(
        max_length=220,
        db_index=True,
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
    )

    team = models.ForeignKey(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='players',
    )

    is_captain = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        self.first_name = self.first_name.strip().title()
        self.last_name = self.last_name.strip().title()

        self.phone = (self.phone or '').strip()

        self.normalized_full_name = (
            f"{self.first_name.lower()} "
            f"{self.last_name.lower()}"
        )

        super().save(*args, **kwargs)

    def __str__(self):
        role = 'Kapitan' if self.is_captain else 'O‘yinchi'
        return f"{self.full_name} - {role}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

