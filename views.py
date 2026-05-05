from io import BytesIO

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .forms import RegistrationForm, StyledAuthenticationForm, TeamMemberFormSet
from .models import PlayerRegistration, Team

MIN_TEAM_MEMBERS = 2
MAX_TEAM_MEMBERS = 5


def normalize_name(first_name: str, last_name: str) -> str:
    return f"{first_name.strip().lower()} {last_name.strip().lower()}"


def find_existing_player(first_name: str, last_name: str):
    return PlayerRegistration.objects.filter(
        normalized_full_name=normalize_name(first_name, last_name)
    ).select_related('team').first()


def get_team_message(player):
    if player.team:
        captain = player.team.players.filter(is_captain=True).first()
        if captain:
            return (
                f"Siz allaqachon ro‘yxatdan o‘tgansiz. "
                f"Siz {captain.first_name} {captain.last_name} jamoasi tarkibidasiz."
            )
        return "Siz allaqachon jamoa tarkibida ro‘yxatdan o‘tgansiz."
    return "Siz allaqachon erkin o‘yinchi sifatida ro‘yxatdan o‘tgansiz."



def all_players_view_main(request):
    # 1. Barcha o'yinchilarni olish
    queryset = PlayerRegistration.objects.select_related('team').order_by('-created_at')

    # 2. Filtrlash qismi (HTML dagi name="" lari bo'yicha)
    q = request.GET.get('q', '')
    status = request.GET.get('status', '')
    role = request.GET.get('role', '')
    major = request.GET.get('major', '')

    if q:
        queryset = queryset.filter(
            Q(first_name__icontains=q) | 
            Q(last_name__icontains=q) | 
            Q(phone__icontains=q) | 
            Q(team__name__icontains=q)
        )
    
    if status:
        queryset = queryset.filter(status=status)
    
    if role == 'captain':
        queryset = queryset.filter(is_captain=True)
    elif role == 'member':
        queryset = queryset.filter(is_captain=False, team__isnull=False)

    if major:
        queryset = queryset.filter(major=major)

    # 3. Context tayyorlash
    # MUHIM: Template-da 'players' ishlatilgan, shuning uchun 'players' deb yuboramiz
    context = {
        'players': queryset,  # HTML dagi {% for player in players %} uchun
        'filters': {          # HTML dagi {{ filters.q }} kabilar uchun
            'q': q,
            'status': status,
            'role': role,
            'major': major,
        },
        'summary': {
            'all_players': PlayerRegistration.objects.count(),
            'teams': Team.objects.count(),
            'captains': PlayerRegistration.objects.filter(is_captain=True).count(),
            'free_players': PlayerRegistration.objects.filter(status='free').count(),
        },
        'page_title': 'Barcha ishtirokchilar',
    }
    
    return render(request, 'registration/all_players.html', context)


def all_players_view(request):
    # Jamoalar va ularning o'yinchilarini olish
    teams = Team.objects.prefetch_related('players').all()
    
    # O'yinchilar va ularning jamoalarini olish
    players = PlayerRegistration.objects.select_related('team').order_by('-created_at')

    # Qidiruv logikasi (ixtiyoriy)
    q = request.GET.get('q', '')
    if q:
        players = players.filter(Q(full_name__icontains=q) | Q(phone__icontains=q))
        teams = teams.filter(Q(name__icontains=q) | Q(players__full_name__icontains=q)).distinct()

    context = {
        'teams': teams,
        'players': players,
        'page_title': 'Ishtirokchilar va Jamoalar',
        'filters': {'q': q}
    }
    return render(request, 'registration/all_players.html', context)


def is_admin_user(user):
    return user.is_authenticated and user.is_staff


def base_context(**extra):
    data = {
        'min_members': MIN_TEAM_MEMBERS,
        'max_members': MAX_TEAM_MEMBERS,
        'site_title': 'Football Team Registration',
    }
    data.update(extra)
    return data


def register_view(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        formset = TeamMemberFormSet(request.POST, prefix='members')

        if form.is_valid() and formset.is_valid():
            first_name = form.cleaned_data['first_name'].strip()
            last_name = form.cleaned_data['last_name'].strip()
            phone = form.cleaned_data['phone'].strip()
            status = form.cleaned_data['status']
            major = form.cleaned_data['major']

            existing_main = find_existing_player(first_name, last_name)
            if existing_main:
                messages.error(request, get_team_message(existing_main))
                return render(request, 'registration/register.html', base_context(form=form, formset=formset))

            if status == 'free':
                PlayerRegistration.objects.create(
                    first_name=first_name,
                    last_name=last_name,
                    major=major,
                    phone=phone,
                    status='free',
                    is_captain=False,
                )
                messages.success(
                    request,
                    "Siz muvaffaqiyatli ro‘yxatdan o‘tdingiz. Sizni futbolda ko‘rishguncha, sizga albatta jamoa topiladi.",
                )
                return redirect('register')

            members = []
            for member_form in formset:
                data = getattr(member_form, 'cleaned_data', None)
                if not data:
                    continue
                mf = data.get('first_name', '').strip()
                ml = data.get('last_name', '').strip()
                if mf and ml:
                    members.append({'first_name': mf, 'last_name': ml})

            if len(members) < MIN_TEAM_MEMBERS:
                messages.error(request, f'Jamoam bor bo‘lsa, kamida {MIN_TEAM_MEMBERS} ta o‘yinchi ism-familiyasi kiritilishi shart.')
                return render(request, 'registration/register.html', base_context(form=form, formset=formset))

            if len(members) > MAX_TEAM_MEMBERS:
                messages.error(request, f'Jamoa a’zolari soni {MAX_TEAM_MEMBERS} tadan oshmasligi kerak.')
                return render(request, 'registration/register.html', base_context(form=form, formset=formset))

            seen = set()
            captain_key = normalize_name(first_name, last_name)

            for member in members:
                key = normalize_name(member['first_name'], member['last_name'])
                full_name = f"{member['first_name']} {member['last_name']}"

                if key == captain_key:
                    messages.error(request, 'Kapitan o‘zini jamoa a’zosi sifatida qayta kirita olmaydi.')
                    return render(request, 'registration/register.html', base_context(form=form, formset=formset))

                if key in seen:
                    messages.error(request, f'{full_name} jamoa ichida takror kiritilgan.')
                    return render(request, 'registration/register.html', base_context(form=form, formset=formset))
                seen.add(key)

                existing_member = find_existing_player(member['first_name'], member['last_name'])
                if existing_member:
                    messages.error(request, get_team_message(existing_member))
                    return render(request, 'registration/register.html', base_context(form=form, formset=formset))

            with transaction.atomic():
                team = Team.objects.create(
                    captain_first_name=first_name,
                    captain_last_name=last_name,
                    captain_phone=phone,
                )

                PlayerRegistration.objects.create(
                    first_name=first_name,
                    last_name=last_name,
                    major=major,
                    phone=phone,
                    status='team',
                    team=team,
                    is_captain=True,
                )

                for member in members:
                    PlayerRegistration.objects.create(
                        first_name=member['first_name'],
                        last_name=member['last_name'],
                        status='team',
                        team=team,
                        is_captain=False,
                    )

            messages.success(request, 'Jamoangiz muvaffaqiyatli ro‘yxatdan o‘tdi.')
            return redirect('register')
    else:
        form = RegistrationForm()
        formset = TeamMemberFormSet(prefix='members')

    return render(request, 'registration/register.html', base_context(form=form, formset=formset))


def football_admin_login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('football_admin_dashboard')

    form = StyledAuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.get_user()
        if not user.is_staff:
            messages.error(request, 'Bu panelga faqat admin foydalanuvchi kira oladi.')
        else:
            login(request, user)
            messages.success(request, 'Admin panelga muvaffaqiyatli kirdingiz.')
            return redirect('football_admin_dashboard')
    return render(request, 'football_admin/login.html', {'form': form})


def football_admin_logout_view(request):
    logout(request)
    messages.success(request, 'Admin paneldan chiqdingiz.')
    return redirect('football_admin_login')


@login_required
@user_passes_test(is_admin_user)
def football_admin_dashboard_view(request):
    all_players = PlayerRegistration.objects.select_related('team')
    teams = Team.objects.all()
    captains = all_players.filter(is_captain=True)
    free_players = all_players.filter(status='free')

    context = {
        'summary': {
            'all_players': all_players.count(),
            'teams': teams.count(),
            'captains': captains.count(),
            'free_players': free_players.count(),
        },
        'latest_players': all_players[:8],
        'latest_teams': teams[:6],
        'page_title': 'Dashboard',
    }
    return render(request, 'football_admin/dashboard.html', context)

@login_required
@user_passes_test(is_admin_user)
def football_admin_players_view(request):
    q = (request.GET.get('q') or '').strip()
    status = (request.GET.get('status') or '').strip()
    role = (request.GET.get('role') or '').strip()
    major = (request.GET.get('major') or '').strip()

    players = PlayerRegistration.objects.select_related('team')

    if q:
        players = players.filter(
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(phone__icontains=q) |
            Q(team__captain_first_name__icontains=q) |
            Q(team__captain_last_name__icontains=q)
        )

    if status in {'free', 'team'}:
        players = players.filter(status=status)

    if role == 'captain':
        players = players.filter(is_captain=True)

    elif role == 'member':
        players = players.filter(
            is_captain=False,
            team__isnull=False
        )

    if major:
        players = players.filter(major=major)

    context = {
        'players': players,
        'page_title': 'Ro‘yxatdan o‘tganlar',
        'filters': {
            'q': q,
            'status': status,
            'role': role,
            'major': major,
        },
    }

    return render(
        request,
        'football_admin/players.html',
        context
    )

@login_required
@user_passes_test(is_admin_user)
def football_admin_teams_view(request):
    q = (request.GET.get('q') or '').strip()

    teams = Team.objects.prefetch_related(
        Prefetch('players', queryset=PlayerRegistration.objects.order_by('-is_captain', 'first_name', 'last_name'))
    ).annotate(team_size=Count('players'))

    if q:
        teams = teams.filter(
            Q(captain_first_name__icontains=q) |
            Q(captain_last_name__icontains=q) |
            Q(captain_phone__icontains=q) |
            Q(players__first_name__icontains=q) |
            Q(players__last_name__icontains=q)
        ).distinct()

    context = {
        'teams': teams,
        'page_title': 'Jamoalar',
        'filters': {'q': q},
    }
    return render(request, 'football_admin/teams.html', context)


@login_required
@user_passes_test(is_admin_user)
def football_admin_team_detail_view(request, team_id):
    team = get_object_or_404(
        Team.objects.prefetch_related(
            Prefetch('players', queryset=PlayerRegistration.objects.order_by('-is_captain', 'first_name', 'last_name'))
        ),
        pk=team_id,
    )
    context = {'team': team, 'page_title': team.team_title}
    return render(request, 'football_admin/team_detail.html', context)


@login_required
@user_passes_test(is_admin_user)
def football_admin_captains_view(request):
    q = (request.GET.get('q') or '').strip()
    captains = PlayerRegistration.objects.filter(is_captain=True).select_related('team')
    if q:
        captains = captains.filter(
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(phone__icontains=q)
        )
    context = {
        'captains': captains,
        'page_title': 'Jamoa sardorlari',
        'filters': {'q': q},
    }
    return render(request, 'football_admin/captains.html', context)


def _style_excel_sheet(ws):
    header_fill = PatternFill('solid', fgColor='1F7A3E')
    sub_fill = PatternFill('solid', fgColor='DFF5E7')
    white_font = Font(color='FFFFFF', bold=True)
    bold_font = Font(bold=True)
    thin = Side(border_style='thin', color='D0D7DE')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical='top', wrap_text=True)
            cell.border = border

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = white_font
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        if row[0].value and isinstance(row[0].value, str) and row[0].value.startswith('JAMOA:'):
            for cell in row:
                cell.fill = sub_fill
                cell.font = bold_font

    for col_idx, column_cells in enumerate(ws.columns, start=1):
        max_length = 0
        for cell in column_cells:
            value = '' if cell.value is None else str(cell.value)
            if len(value) > max_length:
                max_length = len(value)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_length + 2, 14), 38)


def _build_excel_workbook():
    wb = Workbook()

    # =========================
    # 1-SHEET: Barcha registrlar
    # =========================
    ws1 = wb.active
    ws1.title = 'Barcha registrlar'

    ws1.append([
        'ID',
        'Ism',
        'Familiya',
        'Telefon',
        'Yo‘nalish',
        'Holati',
        'Roli',
        'Jamoa',
        'Sana'
    ])

    players = PlayerRegistration.objects.select_related('team').order_by('-created_at')

    for player in players:
        ws1.append([
            player.id,
            player.first_name,
            player.last_name,
            player.phone,
            player.get_major_display() if player.major else '-',
            player.get_status_display(),
            'Kapitan' if player.is_captain else (
                'Jamoa a’zosi' if player.team else 'Erkin o‘yinchi'
            ),
            player.team.team_title if player.team else '-',
            timezone.localtime(player.created_at).strftime('%Y-%m-%d %H:%M'),
        ])

    # =========================
    # 2-SHEET: Erkin o‘yinchilar
    # =========================
    ws2 = wb.create_sheet('Erkin oyinchilar')

    ws2.append([
        'ID',
        'Ism',
        'Familiya',
        'Telefon',
        'Yo‘nalish',
        'Ro‘yxatdan o‘tgan vaqt'
    ])

    free_players = PlayerRegistration.objects.filter(
        status='free'
    ).order_by('-created_at')

    for player in free_players:
        ws2.append([
            player.id,
            player.first_name,
            player.last_name,
            player.phone,
            player.get_major_display() if player.major else '-',
            timezone.localtime(player.created_at).strftime('%Y-%m-%d %H:%M'),
        ])

    # =========================
    # 3-SHEET: Jamoalar
    # =========================
    ws3 = wb.create_sheet('Jamoalar')

    ws3.append([
        'Jamoa ID',
        'Kapitan',
        'Yo‘nalish',
        'Kapitan telefon',
        'Jami o‘yinchi',
        'Yaratilgan vaqt'
    ])

    teams = Team.objects.prefetch_related(
        Prefetch(
            'players',
            queryset=PlayerRegistration.objects.order_by(
                '-is_captain',
                'first_name',
                'last_name'
            )
        )
    )

    for team in teams:
        captain = team.players.filter(is_captain=True).first()

        ws3.append([
            team.id,
            f'{team.captain_first_name} {team.captain_last_name}',
            captain.get_major_display() if captain and captain.major else '-',
            team.captain_phone,
            team.total_players,
            timezone.localtime(team.created_at).strftime('%Y-%m-%d %H:%M'),
        ])

    # =========================
    # 4-SHEET: Jamoa tarkiblari
    # =========================
    ws4 = wb.create_sheet('Jamoa tarkiblari')

    ws4.append([
        'Bo‘lim',
        'Ism',
        'Familiya',
        'Telefon',
        'Yo‘nalish',
        'Roli',
        'Izoh'
    ])

    for team in teams:
        ws4.append([
            f'JAMOA: {team.team_title}',
            '',
            '',
            '',
            '',
            '',
            f'Jamoa ID: {team.id}'
        ])

        for player in team.players.all():
            ws4.append([
                '',
                player.first_name,
                player.last_name,
                player.phone,
                player.get_major_display() if player.major else '-',
                'Kapitan' if player.is_captain else 'A’zo',
                (
                    'Kapitanning telefoni yuqorida ham ko‘rsatilgan'
                    if player.is_captain else ''
                ),
            ])

        ws4.append(['', '', '', '', '', '', ''])

    # =========================
    # STYLE BERISH
    # =========================
    for ws in [ws1, ws2, ws3, ws4]:
        _style_excel_sheet(ws)
        ws.freeze_panes = 'A2'

    return wb


@login_required
@user_passes_test(is_admin_user)
def export_registrations_excel(request):
    wb = _build_excel_workbook()
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"football_registration_export_{timezone.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
