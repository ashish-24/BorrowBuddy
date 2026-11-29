import re
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import User


class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'First Name'}))
    last_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'Last Name'}))
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'bb-form-control', 'placeholder': 'yourname@gmail.com'}),
        help_text="Only personal Gmail addresses ending in @gmail.com are supported."
    )
    phone_number = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': '+91 98765 43210'}))
    city = forms.CharField(max_length=100, required=False, initial="Phagwara", widget=forms.TextInput(attrs={'class': 'bb-form-control'}))
    general_location = forms.CharField(max_length=200, required=False, initial="LPU Campus, Punjab", widget=forms.TextInput(attrs={'class': 'bb-form-control'}))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone_number', 'city', 'general_location')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'bb-form-control', 'placeholder': 'Choose username'})

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError("Email address is required.")

        # Strict Gmail validation
        # Must strictly end in @gmail.com and conform to valid username rules
        gmail_pattern = r'^[a-z0-9][a-z0-9\._-]*[a-z0-9]@gmail\.com$'
        if not email.endswith('@gmail.com'):
            raise forms.ValidationError("Registration is restricted to official Gmail accounts (@gmail.com). Unsupported email domain.")

        if not re.match(gmail_pattern, email):
            raise forms.ValidationError("Please provide a valid Gmail address (e.g., yourname@gmail.com).")

        username_part = email[:-10]
        if len(username_part) < 6 or len(username_part) > 30:
            raise forms.ValidationError("Gmail username must be between 6 and 30 characters.")

        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("An account with this Gmail address already exists. Please log in.")

        return email


class LoginForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'Username or Email'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'bb-form-control', 'placeholder': 'Password'}))


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'phone_number', 'city', 'general_location', 'bio', 'avatar')
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'bb-form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'bb-form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'bb-form-control'}),
            'city': forms.TextInput(attrs={'class': 'bb-form-control'}),
            'general_location': forms.TextInput(attrs={'class': 'bb-form-control'}),
            'bio': forms.Textarea(attrs={'class': 'bb-form-control', 'rows': 4}),
            'avatar': forms.FileInput(attrs={'class': 'bb-form-control'}),
        }


class OTPVerificationForm(forms.Form):
    otp = forms.CharField(
        max_length=6,
        min_length=6,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'bb-form-control',
            'placeholder': '••••••',
            'style': 'letter-spacing: 8px; font-size: 24px; text-align: center; font-weight: 700; max-width: 240px; margin: 0 auto;',
            'autocomplete': 'one-time-code',
            'pattern': '[0-9]{6}',
            'inputmode': 'numeric'
        })
    )
