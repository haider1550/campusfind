from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .mixins import BootstrapFormMixin
from .models import StudentProfile, User


class StudentRegistrationForm(BootstrapFormMixin, UserCreationForm):
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60)
    email = forms.EmailField()
    student_id = forms.CharField(label="Student / Roll No.", max_length=30, required=False)
    department = forms.CharField(max_length=100, required=False)
    phone = forms.CharField(max_length=20, required=False)

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_student_id(self):
        sid = self.cleaned_data.get("student_id", "").strip()
        if sid and StudentProfile.objects.filter(student_id__iexact=sid).exists():
            raise forms.ValidationError("This student ID is already registered.")
        return sid

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.STUDENT  # public registration can only create students
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
            profile = user.profile
            profile.student_id = self.cleaned_data.get("student_id") or None
            profile.department = self.cleaned_data.get("department", "")
            profile.phone = self.cleaned_data.get("phone", "")
            profile.save()
        return user


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    pass


class UserUpdateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This email is used by another account.")
        return email


class ProfileUpdateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ("student_id", "department", "phone", "bio")

    def clean_student_id(self):
        sid = (self.cleaned_data.get("student_id") or "").strip()
        if not sid:
            return None
        if StudentProfile.objects.filter(student_id__iexact=sid).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This student ID is already registered.")
        return sid
