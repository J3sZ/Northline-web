from getpass import getpass
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User


class Command(BaseCommand):
    help = 'Crea o promueve una cuenta de personal interno (OWNER, DEV, ADMINISTRADOR, SOCIO o CAJERO).'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True, help='Correo electrónico de la cuenta')
        parser.add_argument(
            '--role',
            required=True,
            choices=[
                User.Role.OWNER,
                User.Role.DEV,
                User.Role.ADMINISTRADOR,
                User.Role.SOCIO,
                User.Role.CAJERO,
            ],
            help='Rol asignado al usuario',
        )
        parser.add_argument('--name', default='', help='Nombre completo')
        parser.add_argument('--partner-code', default='', help='Código único de socio (opcional)')
        parser.add_argument('--phone', default='', help='Teléfono WhatsApp (opcional)')
        parser.add_argument('--password', default='', help='Contraseña (si se omite, se solicita por consola)')

    def handle(self, *args, **options):
        email = options['email'].strip().lower()
        role = options['role']
        full_name = options['name'].strip()
        partner_code = options['partner_code'].strip().upper()
        phone = options['phone'].strip()
        password = options['password']

        if not password:
            password = getpass('Contraseña (mín. 6 caracteres): ')
            confirm = getpass('Confirmar contraseña: ')
            if password != confirm:
                raise CommandError('Las contraseñas no coinciden.')

        if len(password) < 6:
            raise CommandError('La contraseña debe tener al menos 6 caracteres.')

        parts = full_name.split(' ', 1) if full_name else ['']
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ''

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'username': '',
                'first_name': first_name,
                'last_name': last_name,
                'role': role,
                'partner_code': partner_code or None,
                'phone_whatsapp': phone,
            },
        )
        if not created:
            user.role = role
            if full_name:
                user.first_name = first_name
                user.last_name = last_name
            if partner_code:
                user.partner_code = partner_code
            if phone:
                user.phone_whatsapp = phone

        user.set_password(password)
        user.save()

        action = 'creada' if created else 'actualizada'
        self.stdout.write(
            self.style.SUCCESS(
                f'Cuenta {action}: {user.email} | Rol: {user.get_role_display()} | Usuario: {user.username}'
            )
        )
