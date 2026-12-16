from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileUpdateForm, StudentRegistrationForm, UserUpdateForm


class CampusLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class CampusLogoutView(LogoutView):
    http_method_names = ["post", "options"]  # logout must be a POST (CSRF protected)

    def post(self, request, *args, **kwargs):
        messages.info(request, "You have been logged out.")
        return super().post(request, *args, **kwargs)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard:redirect")
    form = StudentRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome to CampusFind, {user.first_name}! Your account is ready.")
        return redirect("dashboard:redirect")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    user_form = UserUpdateForm(request.POST or None, instance=request.user, prefix="u")
    profile_form = ProfileUpdateForm(request.POST or None, instance=request.user.profile, prefix="p")
    if request.method == "POST" and user_form.is_valid() and profile_form.is_valid():
        user_form.save()
        profile_form.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"user_form": user_form, "profile_form": profile_form})
