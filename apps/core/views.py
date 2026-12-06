from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render


def home(request):
    """Pagina de inicio: panel principal o acceso al sistema."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    return render(request, "core/home.html")


@login_required
def dashboard(request):
    return render(request, "core/home.html")
