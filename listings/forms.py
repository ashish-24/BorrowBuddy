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
            'min_duration_days': forms.NumberInput(attrs={'class': 'bb-form-control'}),
            'max_duration_days': forms.NumberInput(attrs={'class': 'bb-form-control'}),
        }
