from django.conf import settings
from django.contrib import messages
from django.contrib.auth import REDIRECT_FIELD_NAME, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from .forms import RegistrationForm


def _login_redirect_target(request):
    """Accept only same-host redirect targets after successful authentication."""
    target = request.POST.get(REDIRECT_FIELD_NAME) or request.GET.get(REDIRECT_FIELD_NAME)
    if target and url_has_allowed_host_and_scheme(
        target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return target
    return settings.LOGIN_REDIRECT_URL


def register(request):
    """Register a user using Django's built-in user model and validation."""
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    form = RegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Регистрация прошла успешно.')
        return redirect(settings.LOGIN_REDIRECT_URL)

    return render(request, 'home.html', {
        'page_type': 'register',
        'page_title': 'Регистрация',
        'form': form,
    })


def login_view(request):
    """Authenticate a user with Django's standard AuthenticationForm."""
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        return redirect(_login_redirect_target(request))

    return render(request, 'home.html', {
        'page_type': 'login',
        'page_title': 'Вход',
        'form': form,
        'next': request.GET.get(REDIRECT_FIELD_NAME, ''),
    })


@require_POST
def logout_view(request):
    """Log out through POST to avoid state-changing GET requests."""
    logout(request)
    messages.success(request, 'Вы вышли из аккаунта.')
    return redirect(settings.LOGOUT_REDIRECT_URL)


@login_required
def profile(request):
    """Show account data; order history awaits the agreed Order schema."""
    return render(request, 'home.html', {
        'page_type': 'profile',
        'page_title': 'Профиль',
        'profile_user': request.user,
        'order_history_available': False,
        # TODO (DATABASE): add order history to this context after the Order
        # and OrderItem models and their user relationship are approved.
    })
