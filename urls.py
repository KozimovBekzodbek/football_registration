from django.urls import path
from registration import views

urlpatterns = [
    path('', views.register_view, name='register'),
    path('players/', views.all_players_view, name='barchaishtirokchilar'),
    path('footballadminpanel/', views.football_admin_login_view, name='football_admin_login'),
    path('footballadminpanel/logout/', views.football_admin_logout_view, name='football_admin_logout'),
    path('footballadminpanel/dashboard/', views.football_admin_dashboard_view, name='football_admin_dashboard'),
    path('footballadminpanel/players/', views.football_admin_players_view, name='football_admin_players'),
    path('footballadminpanel/teams/', views.football_admin_teams_view, name='football_admin_teams'),
    path('footballadminpanel/teams/<int:team_id>/', views.football_admin_team_detail_view, name='football_admin_team_detail'),
    path('footballadminpanel/captains/', views.football_admin_captains_view, name='football_admin_captains'),
    path('footballadminpanel/export/excel/', views.export_registrations_excel, name='football_admin_export_excel'),
]
