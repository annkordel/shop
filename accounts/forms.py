from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm


User = get_user_model()


class RegistrationForm(UserCreationForm):
    """Registration form based on Django's built-in user model.

    Email is collected because password reset is performed by email. The default
    Django User model does not make email unique at database level, so this form
    checks duplicates before saving. Ask the database owner before adding a DB
    uniqueness constraint or switching to a custom user model.
    """
    email = forms.EmailField(
        required=True,
        max_length=254,
        label='Электронная почта',
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Пользователь с такой электронной почтой уже зарегистрирован.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user
