from decimal import Decimal
import re
from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


def _generate_unique_username(email: str, exclude_pk=None) -> str:
    base = (email.split('@')[0] if email else 'usuario').strip() or 'usuario'
    candidate = base[:120]
    counter = 1
    qs = User.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(username=candidate).exists():
        candidate = f'{base[:110]}_{counter}'
        counter += 1
    return candidate


def _generate_unique_partner_code(role: str, exclude_pk=None) -> str:
    prefix = 'OW' if role == User.Role.OWNER else 'S'
    counter = 1
    qs = User.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while True:
        candidate = f'{prefix}{counter:02d}'
        if not qs.filter(partner_code=candidate).exists():
            return candidate
        counter += 1


class NorthlineUserManager(UserManager):
    def create_user(self, username=None, email=None, password=None, **extra_fields):
        if not email:
            raise ValueError('El correo electrónico es obligatorio.')
        email = self.normalize_email(email)
        if not username:
            username = _generate_unique_username(email)
        return super().create_user(username=username, email=email, password=password, **extra_fields)

    def create_superuser(self, username=None, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', User.Role.DEV)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if not username and email:
            username = _generate_unique_username(email)
        return super().create_superuser(username=username, email=email, password=password, **extra_fields)


class User(AbstractUser):
    """
    Usuario personalizado de Northline Auto Parts con control de acceso por roles (RBAC)
    y código único de socio para vincular SKUs de inventario.
    """

    class Role(models.TextChoices):
        CLIENTE = 'CLIENTE', 'Cliente'
        CAJERO = 'CAJERO', 'Cajero'
        SOCIO = 'SOCIO', 'Socio'
        ADMINISTRADOR = 'ADMINISTRADOR', 'Administrador'
        OWNER = 'OWNER', 'Owner'
        DEV = 'DEV', 'Desarrollador'

    email = models.EmailField('Correo electrónico', unique=True)
    role = models.CharField(
        'Rol',
        max_length=20,
        choices=Role.choices,
        default=Role.CLIENTE,
        db_index=True,
    )
    partner_code = models.CharField(
        'Código único de socio / owner (prefijo SKU)',
        max_length=12,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text='Ej. OW01, S01. Se asigna automáticamente al crear Owner o Socio y se antepone al SKU de tienda.',
    )
    phone_whatsapp = models.CharField('Teléfono / WhatsApp', max_length=25, blank=True)
    cedula_rif = models.CharField('Cédula o RIF', max_length=25, blank=True)
    city = models.CharField('Ciudad', max_length=80, blank=True)
    address = models.TextField('Dirección de entrega', blank=True)
    equity_percentage = models.DecimalField(
        'Participación societaria (%)',
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    updated_at = models.DateTimeField('Actualizado', auto_now=True)

    objects = NorthlineUserManager()

    EMAIL_FIELD = 'email'

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios y Roles'
        ordering = ['id']

    INTERNAL_ROLES = {
        Role.CAJERO,
        Role.SOCIO,
        Role.ADMINISTRADOR,
        Role.OWNER,
        Role.DEV,
    }

    MANAGEMENT_ROLES = {
        Role.ADMINISTRADOR,
        Role.OWNER,
        Role.DEV,
    }

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = _generate_unique_username(self.email, exclude_pk=self.pk)

        if self.role in {self.Role.SOCIO, self.Role.OWNER}:
            if self.partner_code is not None:
                cleaned = re.sub(r'[^A-Za-z0-9]', '', self.partner_code).upper()
                self.partner_code = cleaned or None
            if not self.partner_code:
                self.partner_code = _generate_unique_partner_code(self.role, exclude_pk=self.pk)
        else:
            self.partner_code = None

        if self.role == self.Role.DEV:
            self.is_staff = True
            self.is_superuser = True
        elif self.role in self.INTERNAL_ROLES and not self.is_superuser:
            self.is_staff = True

        super().save(*args, **kwargs)

    @property
    def is_internal_staff(self) -> bool:
        return self.role in self.INTERNAL_ROLES or self.is_superuser

    @property
    def is_management(self) -> bool:
        return self.role in self.MANAGEMENT_ROLES or self.is_superuser

    @property
    def display_name(self) -> str:
        full = self.get_full_name().strip()
        return full or self.username or self.email

    def __str__(self) -> str:
        code = f' [{self.partner_code}]' if self.partner_code else ''
        return f'{self.display_name}{code} ({self.get_role_display()})'
