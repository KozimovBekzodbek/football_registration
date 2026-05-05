import re
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.forms import formset_factory

PHONE_REGEX = re.compile(
    r'^(\+?998)?[\s\-()]*\d[\d\s\-()]{7,}$'
)

MAJOR_CHOICES = (
    ('office', 'Office Pro'),
    ('mobile', 'Mobil dasturlash'),
    ('backend', 'Web dasturlash (Backend)'),
    ('frontend', 'Web dasturlash (Frontend)'),
)

class StyledAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label='Login',
        widget=forms.TextInput(
            attrs={
                'placeholder': 'Admin login',
                'autocomplete': 'username',
            }
        ),
    )
    password = forms.CharField(
        label='Parol',
        widget=forms.PasswordInput(
            attrs={
                'placeholder': 'Parol',
                'autocomplete': 'current-password',
            }
        ),
    )

class RegistrationForm(forms.Form):
    first_name = forms.CharField(
        max_length=100,
        label='Ism',
        widget=forms.TextInput(attrs={'placeholder': 'Masalan: Bekzodbek'}),
    )
    last_name = forms.CharField(
        max_length=100,
        label='Familiya',
        widget=forms.TextInput(attrs={'placeholder': 'Masalan: Kozimov'}),
    )
    phone = forms.CharField(
        max_length=30,
        label='Telefon raqami',
        widget=forms.TextInput(attrs={'placeholder': '+998 90 123 45 67'}),
    )
    
    # YANGI QO'SHILGAN MAYDON:
    team_name = forms.CharField(
        max_length=150,
        required=False, # JavaScript orqali faqat jamoa uchun majburiy qilamiz
        label='Jamoa nomi',
        widget=forms.TextInput(attrs={
            'placeholder': 'Jamoangiz nomini kiriting',
            'id': 'id_team_name'
        }),
    )

    major = forms.ChoiceField(
        label='Yo‘nalish',
        choices=MAJOR_CHOICES,
        required=True,
        widget=forms.RadioSelect,
    )
    status = forms.ChoiceField(
        label='Holatingiz',
        choices=(
            ('free', 'Erkin o‘yinchi'),
            ('team', 'Jamoam bor'),
        ),
        widget=forms.RadioSelect,
    )

    # Validatsiya qismlari
    def clean_first_name(self):
        first_name = (self.cleaned_data.get('first_name') or '').strip()
        if len(first_name) < 2:
            raise forms.ValidationError('Ism juda qisqa.')
        return first_name.title()

    def clean_last_name(self):
        last_name = (self.cleaned_data.get('last_name') or '').strip()
        if len(last_name) < 2:
            raise forms.ValidationError('Familiya juda qisqa.')
        return last_name.title()

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        if not phone:
            raise forms.ValidationError('Telefon raqami majburiy.')
        if not PHONE_REGEX.match(phone):
            raise forms.ValidationError('Telefon raqam noto‘g‘ri formatda.')
        return phone

    # Jamoa nomi uchun qo'shimcha mantiqiy validatsiya
    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get('status')
        team_name = cleaned_data.get('team_name')

        if status == 'team' and not team_name:
            self.add_error('team_name', "Jamoa sifatida ro'yxatdan o'tish uchun nom kiritish shart.")
        
        return cleaned_data


class TeamMemberForm(forms.Form):
    first_name = forms.CharField(
        max_length=100,
        required=False,
        label='A’zo ismi',
        widget=forms.TextInput(attrs={'placeholder': 'A’zo ismi'}),
    )
    last_name = forms.CharField(
        max_length=100,
        required=False,
        label='A’zo familiyasi',
        widget=forms.TextInput(attrs={'placeholder': 'A’zo familiyasi'}),
    )

    def clean(self):
        cleaned_data = super().clean()
        first_name = (cleaned_data.get('first_name') or '').strip()
        last_name = (cleaned_data.get('last_name') or '').strip()

        if first_name and not last_name:
            raise forms.ValidationError('Familiya kiritilishi kerak.')
        if last_name and not first_name:
            raise forms.ValidationError('Ism kiritilishi kerak.')

        cleaned_data['first_name'] = first_name.title()
        cleaned_data['last_name'] = last_name.title()
        return cleaned_data

TeamMemberFormSet = formset_factory(
    TeamMemberForm,
    extra=5,
    max_num=5,
    validate_max=True,
)
