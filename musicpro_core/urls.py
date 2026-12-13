from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

urlpatterns = [
    # Raíz del sitio: redirige al login de la bodega (Evaluación 3)
    path('', RedirectView.as_view(pattern_name='bodega:login', permanent=False), name='inicio'),
    path('admin/', admin.site.urls),
    path('bodega/', include('bodega.urls')),

    # API interna (Evaluación 4): autenticación JWT + CRUD de productos
    path('api/v0/', include('api.urls_v0')),
]
