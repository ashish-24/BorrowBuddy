from django import forms
from .models import Item, Category, ItemImage


class ItemForm(forms.ModelForm):
    primary_image = forms.ImageField(required=False, widget=forms.FileInput(attrs={'class': 'bb-form-control'}))

    class Meta:
        model = Item
        fields = [
            'title', 'category', 'description', 'condition',
            'daily_price', 'is_free', 'security_deposit',
            'location_name', 'distance_km', 'rules', 'pickup_instructions',
            'min_duration_days', 'max_duration_days', 'community'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'e.g. Sony Alpha A6400 Camera or Scientific Calculator'}),
            'category': forms.Select(attrs={'class': 'bb-form-control'}),
            'community': forms.Select(attrs={'class': 'bb-form-control'}),
            'description': forms.Textarea(attrs={'class': 'bb-form-control', 'rows': 4, 'placeholder': 'Describe what is included, specifications, and condition...'}),
            'condition': forms.Select(attrs={'class': 'bb-form-control'}),
            'daily_price': forms.NumberInput(attrs={'class': 'bb-form-control', 'placeholder': '₹/day'}),
            'is_free': forms.CheckboxInput(attrs={'style': 'accent-color:var(--color-primary);width:18px;height:18px;'}),
            'security_deposit': forms.NumberInput(attrs={'class': 'bb-form-control', 'placeholder': 'Optional deposit amount'}),
            'location_name': forms.TextInput(attrs={'class': 'bb-form-control', 'placeholder': 'e.g. LPU Campus, Block 34 / Central Library'}),
            'distance_km': forms.NumberInput(attrs={'class': 'bb-form-control', 'step': '0.1'}),
            'rules': forms.Textarea(attrs={'class': 'bb-form-control', 'rows': 2, 'placeholder': 'Borrowing terms, return cleaning rules...'}),
            'pickup_instructions': forms.Textarea(attrs={'class': 'bb-form-control', 'rows': 2, 'placeholder': 'Preferred meetup spot or hostel block...'}),
            'min_duration_days': forms.NumberInput(attrs={'class': 'bb-form-control', 'min': '1'}),
            'max_duration_days': forms.NumberInput(attrs={'class': 'bb-form-control', 'min': '1'}),
        }

    def clean(self):
        cleaned = super().clean()
        daily_price = cleaned.get('daily_price')
        security_deposit = cleaned.get('security_deposit')
        distance_km = cleaned.get('distance_km')
        min_days = cleaned.get('min_duration_days')
        max_days = cleaned.get('max_duration_days')

        if daily_price is not None and daily_price < 0:
            self.add_error('daily_price', "Daily price cannot be negative.")
        if security_deposit is not None and security_deposit < 0:
            self.add_error('security_deposit', "Security deposit cannot be negative.")
        if distance_km is not None and distance_km < 0:
            self.add_error('distance_km', "Distance cannot be negative.")
        if min_days is not None and min_days < 1:
            self.add_error('min_duration_days', "Minimum borrow duration must be at least 1 day.")
        if min_days is not None and max_days is not None and max_days < min_days:
            self.add_error('max_duration_days', "Maximum duration must be greater than or equal to minimum duration.")
        return cleaned
