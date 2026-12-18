from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Room


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=False)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email")


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ("name", "description")
