from getpass import getpass
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User


class Command(BaseCommand):
    help = 'Crea o actualiza una cuenta de personal interno con uno o más roles (OWNER, DEV, ADMINISTRADOR, SOCIO, CAJERO).'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True, help='Correo electrónico de la cuenta')
        parser.add_argument(
            '--role',
            choices=[
                User.Role.OWNER,
                User.Role.DEV,
                User.Role.ADMINISTRADOR,
                User.Role.SOCIO,
                User.Role.CAJERO,
            ],
            help='Rol principal asignado al usuario',
        )
        parser.add_argument(
            '--roles',
            nargs='+',
            choices=[
                User.Role.OWNER,
                User.Role.DEV,
                User.Role.ADMINISTRADOR,
                User.Role.SOCIO,
                User.Role.CAJERO,
            ],
            help='Lista de roles múltiples (ej. --roles OWNER DEV)',
        )
        parser.add_argument('--name', default='', help='Nombre completo')
        parser.add_argument('--partner-code', default='', help='Código único de socio/owner (opcional)')
        parser.add_argument('--phone', default='', help='Teléfono WhatsApp (opcional)')
        parser.add_argument('--password', default='', help='Contraseña (si se omite en cuenta existente se conserva)')

    def handle(self, *args, **options):
        email = options['email'].strip().lower()
        roles_list = list(options.get('roles') or [])
        if options.get('role') and options['role'] not in roles_list:
            roles_list.insert(0, options['role'])
        if not roles_list:
            raise CommandError('Debes indicar --role o --roles (ej. --roles OWNER DEV).')

        full_name = options['name'].strip()
        partner_code = options['partner_code'].strip().upper()
        phone = options['phone'].strip()
        password = options['password']

        existing = User.objects.filter(email=email).first()
        if not existing and not password:
            password = getpass('Contraseña (mín. 6 caracteres): ')
            confirm = getpass('Confirmar contraseña: ')
            if password != confirm:
                raise CommandError('Las contraseñas no coinciden.')

        if password and len(password) < 6:
            raise CommandError('La contraseña debe tener al menos 6 caracteres.')

        parts = full_name.split(' ', 1) if full_name else ['']
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ''

        if existing:
            merged_roles = list(dict.fromkeys([*roles_list]))
            existing.roles = merged_roles
            existing.role = merged_roles[0]
            if full_name:
                existing.first_name = first_name
                existing.last_name = last_name
            if partner_code:
                existing.partner_code = partner_code
            if phone:
                existing.phone_whatsapp = phone
            if password:
                existing.set_password(password)
            existing.save()
            user = existing
            action = 'actualizada'
        else:
            user = User.objects.create_user(
                username='',
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                role=roles_list[0],
                roles=roles_list,
                partner_code=partner_code or None,
                phone_whatsapp=phone,
            )
            action = 'creada'

        self.stdout.write(
            self.style.SUCCESS(
                f'Cuenta {action}: {user.email} | Roles: {user.get_roles_display()} | Usuario: {user.username}'
            )
        )
