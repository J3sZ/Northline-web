from django.contrib.auth import authenticate
from django.db.models import Q
from rest_framework import serializers

from .models import User


class UserPublicSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    role_label = serializers.CharField(source='get_role_display', read_only=True)
    role_labels = serializers.SerializerMethodField()
    roles_display = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'name',
            'role',
            'roles',
            'role_label',
            'role_labels',
            'roles_display',
            'partner_code',
            'phone_whatsapp',
            'cedula_rif',
            'city',
            'address',
            'equity_percentage',
            'is_active',
            'date_joined',
        ]
        read_only_fields = [
            'id',
            'role',
            'roles',
            'partner_code',
            'equity_percentage',
            'is_active',
            'date_joined',
        ]

    def get_name(self, obj) -> str:
        return obj.display_name

    def get_roles(self, obj) -> list[str]:
        return obj.get_roles()

    def get_role_labels(self, obj) -> list[str]:
        return obj.get_role_labels()

    def get_roles_display(self, obj) -> str:
        return obj.get_roles_display()


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=25, required=False, allow_blank=True, default='')
    cedula_rif = serializers.CharField(max_length=25, required=False, allow_blank=True, default='')
    city = serializers.CharField(max_length=80, required=False, allow_blank=True, default='')
    password = serializers.CharField(min_length=6, write_only=True)

    def validate_email(self, value: str) -> str:
        clean = value.strip().lower()
        if User.objects.filter(email__iexact=clean).exists():
            raise serializers.ValidationError('Ya existe una cuenta registrada con este correo.')
        return clean

    def create(self, validated_data):
        full_name = validated_data['name'].strip()
        parts = full_name.split(' ', 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ''

        user = User.objects.create_user(
            username='',
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=first_name,
            last_name=last_name,
            phone_whatsapp=validated_data.get('phone', '').strip(),
            cedula_rif=validated_data.get('cedula_rif', '').strip(),
            city=validated_data.get('city', '').strip(),
            role=User.Role.CLIENTE,
        )
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(help_text='Correo electrónico o nombre de usuario')
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        identifier = attrs.get('email', '').strip()
        password = attrs.get('password', '')
        if not identifier or not password:
            raise serializers.ValidationError('Ingresa tu correo/usuario y contraseña.')

        matched_user = User.objects.filter(
            Q(email__iexact=identifier) | Q(username__iexact=identifier)
        ).first()

        if not matched_user:
            raise serializers.ValidationError('Credenciales inválidas.')

        user = authenticate(username=matched_user.username, password=password)
        if not user:
            raise serializers.ValidationError('Credenciales inválidas.')
        if not user.is_active:
            raise serializers.ValidationError('Esta cuenta se encuentra desactivada.')

        attrs['user'] = user
        return attrs


class AdminUserManageSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=6)
    name = serializers.SerializerMethodField()
    roles = serializers.ListField(
        child=serializers.ChoiceField(choices=User.Role.choices),
        required=False,
    )
    role_label = serializers.CharField(source='get_role_display', read_only=True)
    role_labels = serializers.SerializerMethodField()
    roles_display = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'name',
            'role',
            'roles',
            'role_label',
            'role_labels',
            'roles_display',
            'partner_code',
            'phone_whatsapp',
            'cedula_rif',
            'city',
            'address',
            'equity_percentage',
            'is_active',
            'password',
            'date_joined',
        ]
        read_only_fields = ['id', 'date_joined']

    def get_name(self, obj) -> str:
        return obj.display_name

    def get_role_labels(self, obj) -> list[str]:
        return obj.get_role_labels()

    def get_roles_display(self, obj) -> str:
        return obj.get_roles_display()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['roles'] = instance.get_roles()
        return data

    def _assert_can_assign_role(self, actor, target_role: str):
        if not actor:
            return
        if actor.is_superuser or actor.has_role(User.Role.DEV):
            return
        if actor.has_role(User.Role.OWNER):
            if target_role == User.Role.DEV:
                raise serializers.ValidationError(
                    'Solo el rol DEV puede crear o asignar usuarios DEV.'
                )
            return
        if actor.has_role(User.Role.ADMINISTRADOR):
            allowed_for_admin = {User.Role.CLIENTE, User.Role.CAJERO}
            if target_role not in allowed_for_admin:
                raise serializers.ValidationError(
                    'Un Administrador solo puede asignar roles Cliente o Cajero.'
                )
            return
        raise serializers.ValidationError('No tienes permisos para asignar roles.')

    def validate(self, attrs):
        attrs = super().validate(attrs)
        request = self.context.get('request')
        actor = getattr(request, 'user', None)

        raw_roles = attrs.get('roles')
        raw_role = attrs.get('role')

        if raw_roles is not None:
            dedup = []
            for r in raw_roles:
                if r not in dedup:
                    dedup.append(r)
            if not dedup:
                raise serializers.ValidationError({'roles': 'Selecciona al menos un rol.'})
            if len(dedup) > 1 and User.Role.CLIENTE in dedup:
                dedup = [r for r in dedup if r != User.Role.CLIENTE]
            for r in dedup:
                self._assert_can_assign_role(actor, r)
            attrs['roles'] = dedup
            order_idx = {code: idx for idx, code in enumerate(User.ROLE_PRECEDENCE)}
            attrs['role'] = sorted(dedup, key=lambda c: order_idx.get(c, 99))[0]
        elif raw_role is not None:
            self._assert_can_assign_role(actor, raw_role)
            attrs['roles'] = [raw_role]

        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        return instance
