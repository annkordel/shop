from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile, name='profile'),

    path(
        'password/change/',
        auth_views.PasswordChangeView.as_view(
            template_name='home.html',
            extra_context={'page_type': 'password_change', 'page_title': 'Смена пароля'},
            success_url=reverse_lazy('accounts:password_change_done'),
        ),
        name='password_change',
    ),
    path(
        'password/change/done/',
        auth_views.PasswordChangeDoneView.as_view(
            template_name='home.html',
            extra_context={'page_type': 'password_change_done', 'page_title': 'Пароль изменён'},
        ),
        name='password_change_done',
    ),
    path(
        'password/reset/',
        auth_views.PasswordResetView.as_view(
            template_name='home.html',
            email_template_name='accounts/password_reset_email.html',
            subject_template_name='accounts/password_reset_subject.txt',
            extra_context={'page_type': 'password_reset', 'page_title': 'Восстановление пароля'},
            success_url=reverse_lazy('accounts:password_reset_done'),
        ),
        name='password_reset',
    ),
    path(
        'password/reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='home.html',
            extra_context={'page_type': 'password_reset_done', 'page_title': 'Письмо отправлено'},
        ),
        name='password_reset_done',
    ),
    path(
        'password/reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='home.html',
            extra_context={'page_type': 'password_reset_confirm', 'page_title': 'Новый пароль'},
            success_url=reverse_lazy('accounts:password_reset_complete'),
        ),
        name='password_reset_confirm',
    ),
    path(
        'password/reset/complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='home.html',
            extra_context={'page_type': 'password_reset_complete', 'page_title': 'Пароль восстановлен'},
        ),
        name='password_reset_complete',
    ),
]
