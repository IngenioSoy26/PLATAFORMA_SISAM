from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse_lazy

from .forms import LoginForm


class SisamLoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class SisamLogoutView(auth_views.LogoutView):
    next_page = reverse_lazy("accounts:login")


@login_required
def profile(request):
    return render(request, "accounts/profile.html")
