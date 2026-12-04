from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import User


class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'First Name'}))
    last_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'Last Name'}))
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'bb-form-control', 'placeholder': 'you@example.com'})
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
        if 'password1' in self.fields:
            self.fields['password1'].widget.attrs.update({'class': 'bb-form-control', 'placeholder': 'Create a strong password'})
        if 'password2' in self.fields:
            self.fields['password2'].widget.attrs.update({'class': 'bb-form-control', 'placeholder': 'Confirm your password'})

    def clean_username(self):
        username = self.cleaned_data.get('username', '').strip()
        if not username:
            raise forms.ValidationError("Username is required.")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken. Please choose another.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError("Email address is required.")

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists. Please log in.")

        return email


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Username or Email",
        widget=forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'Username or Email'})
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={'class': 'bb-form-control', 'placeholder': 'Password'})
    )

    def clean_username(self):
        return self.cleaned_data.get('username', '').strip()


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
