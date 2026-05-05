from django.contrib import admin
from .models import PlayerRegistration, Team


@admin.register(PlayerRegistration)
class PlayerRegistrationAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'phone', 'status', 'team', 'is_captain', 'created_at')
    search_fields = ('first_name', 'last_name', 'phone', 'normalized_full_name')
    list_filter = ('status', 'is_captain', 'created_at')
    autocomplete_fields = ('team',)


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ('id', 'captain_first_name', 'captain_last_name', 'captain_phone', 'created_at')
    search_fields = ('captain_first_name', 'captain_last_name', 'captain_phone')
