from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .permissions import IsManagementUser
from .serializers import (
    AdminUserManageSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserPublicSerializer,
)


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {
                'token': token.key,
                'user': UserPublicSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])
        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {
                'token': token.key,
                'user': UserPublicSerializer(user).data,
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response({'detail': 'Sesión cerrada correctamente.'})


class MeView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserPublicSerializer

    def get_object(self):
        return self.request.user


class RoleListView(APIView):
    permission_classes = [IsManagementUser]

    def get(self, request):
        return Response(
            [{'code': code, 'label': label} for code, label in User.Role.choices]
        )


class UserManagementViewSet(viewsets.ModelViewSet):
    """
    Gestión de usuarios y asignación de roles para Dueño, Administrador y Dev.
    """

    queryset = User.objects.all().order_by('id')
    serializer_class = AdminUserManageSerializer
    permission_classes = [IsManagementUser]

    def get_queryset(self):
        qs = super().get_queryset()
        actor = self.request.user
        role_filter = self.request.query_params.get('role')
        visible_ids = []
        for u in qs:
            if not actor.is_superuser and not actor.has_role(User.Role.DEV):
                if actor.has_role(User.Role.OWNER):
                    if u.has_role(User.Role.DEV):
                        continue
                elif actor.has_role(User.Role.ADMINISTRADOR):
                    if any(r not in {User.Role.CLIENTE, User.Role.CAJERO} for r in u.get_roles()):
                        continue
            if role_filter and not u.has_role(role_filter):
                continue
            visible_ids.append(u.id)
        return qs.filter(pk__in=visible_ids)
