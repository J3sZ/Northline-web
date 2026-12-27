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
        extra_fields.setdefault('roles', [User.Role.DEV])
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if not username and email:
            username = _generate_unique_username(email)
        return super().create_superuser(username=username, email=email, password=password, **extra_fields)


class User(AbstractUser):
    """
    Usuario personalizado de Northline Auto Parts con control de acceso por múltiples roles (RBAC)
    y código único de socio/owner para vincular SKUs de inventario.
    """

    class Role(models.TextChoices):
        CLIENTE = 'CLIENTE', 'Cliente'
        CAJERO = 'CAJERO', 'Cajero'
        SOCIO = 'SOCIO', 'Socio'
        ADMINISTRADOR = 'ADMINISTRADOR', 'Administrador'
        OWNER = 'OWNER', 'Owner'
        DEV = 'DEV', 'Desarrollador'

    ROLE_PRECEDENCE = [
        Role.DEV,
        Role.OWNER,
        Role.ADMINISTRADOR,
        Role.SOCIO,
        Role.CAJERO,
        Role.CLIENTE,
    ]
    ROLE_LABELS = dict(Role.choices)

    email = models.EmailField('Correo electrónico', unique=True)
    role = models.CharField(
        'Rol principal',
        max_length=20,
        choices=Role.choices,
        default=Role.CLIENTE,
        db_index=True,
    )
    roles = models.JSONField(
        'Roles asignados',
        default=list,
        blank=True,
        help_text='Lista de roles activos asignados al usuario (ej. ["OWNER", "DEV"]).',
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

    def _normalize_roles(self) -> list[str]:
        valid = set(self.Role.values)
        raw_list = list(self.roles) if isinstance(self.roles, (list, tuple)) else []
        cleaned = []
        for item in raw_list:
            code = str(item or '').strip().upper()
            if code in valid and code not in cleaned:
                cleaned.append(code)
        if not cleaned:
            primary = (self.role or self.Role.CLIENTE).upper()
            cleaned = [primary if primary in valid else self.Role.CLIENTE]
        if len(cleaned) > 1 and self.Role.CLIENTE in cleaned:
            cleaned = [r for r in cleaned if r != self.Role.CLIENTE]
        order_idx = {code: idx for idx, code in enumerate(self.ROLE_PRECEDENCE)}
        cleaned.sort(key=lambda c: order_idx.get(c, 99))
        return cleaned

    def get_roles(self) -> list[str]:
        return self._normalize_roles()

    def has_role(self, *allowed_roles: str) -> bool:
        user_roles = set(self.get_roles())
        return any(r in user_roles for r in allowed_roles)

    def get_role_labels(self) -> list[str]:
        return [self.ROLE_LABELS.get(r, r) for r in self.get_roles()]

    def get_roles_display(self) -> str:
        return ' · '.join(self.get_role_labels())

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = _generate_unique_username(self.email, exclude_pk=self.pk)

        normalized_roles = self._normalize_roles()
        self.roles = normalized_roles
        self.role = normalized_roles[0]

        if self.has_role(self.Role.SOCIO, self.Role.OWNER):
            if self.partner_code is not None:
                cleaned = re.sub(r'[^A-Za-z0-9]', '', self.partner_code).upper()
                self.partner_code = cleaned or None
            if not self.partner_code:
                code_role = self.Role.OWNER if self.has_role(self.Role.OWNER) else self.Role.SOCIO
                self.partner_code = _generate_unique_partner_code(code_role, exclude_pk=self.pk)
        else:
            self.partner_code = None

        if self.has_role(self.Role.DEV):
            self.is_staff = True
            self.is_superuser = True
        elif any(r in self.INTERNAL_ROLES for r in normalized_roles) and not self.is_superuser:
            self.is_staff = True

        super().save(*args, **kwargs)

    @property
    def is_internal_staff(self) -> bool:
        return any(r in self.INTERNAL_ROLES for r in self.get_roles()) or self.is_superuser

    @property
    def is_management(self) -> bool:
        return any(r in self.MANAGEMENT_ROLES for r in self.get_roles()) or self.is_superuser

    @property
    def is_restricted_socio(self) -> bool:
        return self.has_role(self.Role.SOCIO) and not self.is_management

    @property
    def is_cashier_only(self) -> bool:
        return (
            self.has_role(self.Role.CAJERO)
            and not self.has_role(self.Role.SOCIO)
            and not self.is_management
        )

    @property
    def display_name(self) -> str:
        full = self.get_full_name().strip()
        return full or self.username or self.email

    def __str__(self) -> str:
        code = f' [{self.partner_code}]' if self.partner_code else ''
        return f'{self.display_name}{code} ({self.get_roles_display()})'
