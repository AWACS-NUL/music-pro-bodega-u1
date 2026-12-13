from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


# Credenciales de prueba documentadas en README.md (solo para desarrollo / evaluación)
USUARIOS_DEMO = [
    # username, password, is_staff, is_superuser
    ('demo_admin', 'MusicPro2026!', True, True),
    ('demo_operador', 'MusicPro2026!', False, False),
    # Usuario técnico con el que la bodega aliada consume nuestra API /api/v1/
    ('partner_bodega', 'MusicPro2026!', False, False),
]


class Command(BaseCommand):
    help = 'Crea (o restablece) los usuarios de prueba demo_admin, demo_operador y partner_bodega.'

    def handle(self, *args, **options):
        for username, password, is_staff, is_superuser in USUARIOS_DEMO:
            usuario, creado = User.objects.get_or_create(username=username)
            usuario.is_staff = is_staff
            usuario.is_superuser = is_superuser
            usuario.is_active = True
            usuario.set_password(password)  # se guarda hasheada con PBKDF2
            usuario.save()

            accion = 'creado' if creado else 'restablecido'
            self.stdout.write(self.style.SUCCESS(f'Usuario "{username}" {accion}.'))
