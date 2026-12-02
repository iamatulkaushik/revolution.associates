"""
Sapp/app/owners.py — superadmin screens for company owners (the Capp logins).

Works on the CURRENT Capp.CompanyOwnerProfile (access flags). The older assign view used fields
that no longer exist on the model (owner_id, suspension fields), so it failed on every submit
behind a catch-all message. Everything here is superadmin only.

    assign_company_owner   company page form: create a new user as owner, or pick an existing one
    list_owners            all owners + companies that have none
    edit_owner             name, email, mobile, access flags
    toggle_owner           suspend / enable (blocks Capp login at once)
    reset_owner_password   set a new password (old sessions end automatically)
"""
import logging
import re

from django import forms
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from Capp.models import CompanyOwnerProfile
from Sapp.app.company import Company
from Sapp.decorators import superadmin_required

logger = logging.getLogger(__name__)

FLAGS = [
    ('can_view_employees', 'Employees'), ('can_view_attendance', 'Attendance'),
    ('can_view_wages', 'Wages and payroll'), ('can_view_compliance', 'Compliance calendar'),
    ('can_view_reports', 'Reports and documents'), ('can_view_statutory', 'Statutory'),
    ('can_download_pdf', 'Download PDFs'), ('can_manage_masters', 'Manage masters and billing'),
]


class OwnerError(Exception):
    """A problem the superadmin can fix; the message is shown as is."""


def eligible_owner_users(company):
    """Plain users that belong to nobody yet, plus this company's current owner."""
    free = User.objects.filter(
        is_active=True, is_superuser=False, owner_profile__isnull=True,
        operator_profile__isnull=True, associate_profile__isnull=True, profile__isnull=True)
    current = CompanyOwnerProfile.objects.filter(company=company).values_list('user_id', flat=True)
    return User.objects.filter(Q(pk__in=free.values('pk')) | Q(pk__in=list(current))).order_by('username')


def owner_context(company):
    """What the company page needs to show the owner box (works on GET and failed POST)."""
    current = CompanyOwnerProfile.objects.filter(company=company).select_related('user').first()
    return {'current_owner': current, 'eligible_users': eligible_owner_users(company)}


def _mobile(raw):
    raw = (raw or '').strip()
    if raw and not re.fullmatch(r'\d{10}', raw):
        raise OwnerError('Mobile must be 10 digits.')
    return raw


def _new_user(post):
    username = post.get('username', '').strip()
    if not username:
        raise OwnerError('Username is required.')
    if User.objects.filter(username__iexact=username).exists():
        raise OwnerError(f'Username "{username}" is already taken.')
    p1, p2 = post.get('password1', ''), post.get('password2', '')
    if p1 != p2:
        raise OwnerError('Passwords do not match.')
    try:
        validate_password(p1)
    except ValidationError as e:
        raise OwnerError(' '.join(e.messages))
    return User.objects.create_user(username=username, email=post.get('email', '').strip(), password=p1)


@superadmin_required
def assign_company_owner(request, company_id):
    company = get_object_or_404(Company, company_id=company_id)
    if request.method != 'POST':
        return redirect('alter_company', company_id=company_id)
    try:
        mobile = _mobile(request.POST.get('mobile'))
        with transaction.atomic():
            if request.POST.get('mode') == 'new':
                user = _new_user(request.POST)
            else:
                user = eligible_owner_users(company).filter(pk=request.POST.get('user_id') or 0).first()
                if user is None:
                    raise OwnerError('Select a user from the list, or create a new one.')
            other = CompanyOwnerProfile.objects.filter(user=user).exclude(company=company).first()
            if other:
                raise OwnerError(f'{user.username} already owns {other.company.company_name}.')
            profile = CompanyOwnerProfile.objects.filter(company=company).first()
            if profile:                                   # replacing: the old owner loses access
                profile.user, profile.mobile = user, mobile or profile.mobile
                profile.is_active = True
                profile.save()
            else:
                profile = CompanyOwnerProfile.objects.create(
                    user=user, company=company, mobile=mobile, created_by=request.user)
        logger.info("Owner '%s' set for company_id=%s by superadmin='%s'",
                    user.username, company_id, request.user.username)
        messages.success(request, f'{user.username} is now the owner of {company.company_name}.')
    except OwnerError as e:
        messages.error(request, str(e))
    except Exception:
        logger.exception('Owner assignment failed for company_id=%s', company_id)
        messages.error(request, 'Could not assign the owner. The error was logged; please try again.')
    return redirect('alter_company', company_id=company_id)


class OwnerEditForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)

    class Meta:
        model = CompanyOwnerProfile
        fields = ['designation', 'mobile'] + [f for f, _ in FLAGS]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        u = self.instance.user
        self.fields['first_name'].initial, self.fields['last_name'].initial = u.first_name, u.last_name
        self.fields['email'].initial = u.email
        self.order_fields(['first_name', 'last_name', 'email', 'designation', 'mobile'] + [f for f, _ in FLAGS])
        for name, field in self.fields.items():
            if not isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault('class', 'form-control')
        for f, label in FLAGS:
            self.fields[f].label = label

    def clean_mobile(self):
        try:
            return _mobile(self.cleaned_data.get('mobile')) or None
        except OwnerError as e:
            raise forms.ValidationError(str(e))

    def save(self, commit=True):
        profile = super().save(commit)
        u = profile.user
        u.first_name, u.last_name = self.cleaned_data['first_name'], self.cleaned_data['last_name']
        u.email = self.cleaned_data['email']
        if commit:
            u.save()
        return profile


def _status(o):
    return 'Active' if o.can_access_system() else 'Suspended'


@superadmin_required
def list_owners(request):
    q = request.GET.get('q', '').strip()
    owners = CompanyOwnerProfile.objects.select_related('user', 'company').order_by('company__company_name')
    if q:
        owners = owners.filter(Q(user__username__icontains=q) | Q(company__company_name__icontains=q)
                               | Q(mobile__icontains=q) | Q(user__email__icontains=q))
    rows = [{'o': o, 'status': _status(o), 'operators': o.company.operators.filter(is_active=True).count()}
            for o in owners]
    without = Company.objects.exclude(
        company_id__in=CompanyOwnerProfile.objects.values('company_id')).order_by('company_name')
    return render(request, 'Sapp/owners/list_owners.html', {'rows': rows, 'q': q, 'without_owner': without})


@superadmin_required
def edit_owner(request, owner_id):
    owner = get_object_or_404(CompanyOwnerProfile.objects.select_related('user', 'company'), pk=owner_id)
    form = OwnerEditForm(request.POST or None, instance=owner)
    if request.method == 'POST' and form.is_valid():
        form.save()
        logger.info("Owner id=%s edited by superadmin='%s'", owner_id, request.user.username)
        messages.success(request, 'Owner saved.')
        return redirect('list_owners')
    return render(request, 'Sapp/owners/edit_owner.html', {
        'form': form, 'owner': owner, 'flag_fields': [form[f] for f, _ in FLAGS],
        'person_fields': [form[f] for f in ('first_name', 'last_name', 'email', 'designation', 'mobile')]})


@superadmin_required
def toggle_owner(request, owner_id):
    owner = get_object_or_404(CompanyOwnerProfile.objects.select_related('user'), pk=owner_id)
    if request.method == 'POST':
        owner.is_active = not owner.is_active
        owner.save(update_fields=['is_active', 'updated_at'])
        logger.info("Owner '%s' %s by superadmin='%s'", owner.user.username,
                    'enabled' if owner.is_active else 'suspended', request.user.username)
        messages.success(request, f"{owner.user.username} {'enabled' if owner.is_active else 'suspended'}.")
    return redirect('list_owners')


@superadmin_required
def reset_owner_password(request, owner_id):
    owner = get_object_or_404(CompanyOwnerProfile.objects.select_related('user'), pk=owner_id)
    if request.method == 'POST':
        new, confirm = request.POST.get('new_password', ''), request.POST.get('confirm_password', '')
        if new != confirm:
            messages.error(request, 'Passwords do not match!')
        else:
            try:
                validate_password(new, user=owner.user)
            except ValidationError as ve:
                for error in ve.messages:
                    messages.error(request, error)
            else:
                owner.user.set_password(new)
                owner.user.save()
                logger.info("Password reset for owner id=%s by superadmin='%s'", owner_id, request.user.username)
                messages.success(request, f'Password reset for {owner.user.username}.')
                return redirect('edit_owner', owner_id=owner_id)
    return render(request, 'Sapp/users/reset_password.html', {
        'user_obj': owner, 'user_type': 'Owner', 'redirect_url': 'edit_owner'})
