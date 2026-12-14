from django.urls import path

from . import views_operacion, views_v0

app_name = 'api_v0'

urlpatterns = [
    # Autenticación JWT
    path('auth/login/', views_v0.LoginView.as_view(), name='login'),
    path('auth/refresh/', views_v0.RefreshView.as_view(), name='refresh'),
    path('auth/me/', views_v0.MeView.as_view(), name='me'),

    # Catálogos para los <select> del frontend React
    path('catalogos/', views_v0.CatalogosView.as_view(), name='catalogos'),

    # CRUD Productos
    path('products/', views_v0.ProductoListCreateView.as_view(), name='product_list'),
    path('products/<int:pk>/', views_v0.ProductoDetailView.as_view(), name='product_detail'),

    # ---------- Operación de la SPA unificada ----------

    # Dashboard ejecutivo (cualquier usuario autenticado)
    path('dashboard/', views_operacion.DashboardView.as_view(), name='dashboard'),

    # Órdenes de despacho (procesar el despacho exige Supervisor o Administrador)
    path('despachos/', views_operacion.DespachoListCreateView.as_view(), name='despacho_list'),
    path('despachos/<int:pk>/', views_operacion.DespachoDetailView.as_view(), name='despacho_detail'),
    path('despachos/<int:pk>/despachar/', views_operacion.DespacharView.as_view(), name='despacho_despachar'),

    # Puente hacia la integración bilateral /api/v1/ (Supervisor o Administrador)
    path('integracion/bitacora/', views_operacion.BitacoraIntegracionView.as_view(), name='integracion_bitacora'),
    path('integracion/ejecutar/', views_operacion.EjecutarIntegracionView.as_view(), name='integracion_ejecutar'),

    # Gestión de usuarios (solo Administrador)
    path('usuarios/', views_operacion.UsuarioListCreateView.as_view(), name='usuario_list'),
    path('usuarios/<int:pk>/', views_operacion.UsuarioDetailView.as_view(), name='usuario_detail'),
]
