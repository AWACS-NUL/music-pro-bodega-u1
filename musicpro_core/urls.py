from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

from api import views_web

urlpatterns = [
    # Raíz del sitio: redirige al login de la bodega (Evaluación 3)
    path('', RedirectView.as_view(pattern_name='bodega:login', permanent=False), name='inicio'),
    path('admin/', admin.site.urls),
    # Panel web de integración con la bodega aliada (va antes del include de bodega)
    path('bodega/integracion/', views_web.integracion, name='integracion'),
    path('bodega/', include('bodega.urls')),

    # API interna (Evaluación 4): autenticación JWT + CRUD de productos
    path('api/v0/', include('api.urls_v0')),

    # API Externa Bilateral (Evaluación 4): rol Proveedor con JWT Bearer
    path('api/v1/', include('api.urls_v1')),
]
