from django.urls import path

from . import views_v0, views_v1

app_name = 'api_v1'

urlpatterns = [
    # Autenticación JWT (se reutilizan las mismas vistas de SimpleJWT de /api/v0/)
    path('auth/login/', views_v0.LoginView.as_view(), name='login'),
    path('auth/refresh/', views_v0.RefreshView.as_view(), name='refresh'),

    # Rol Proveedor: catálogo, stock e inventario
    path('productos/', views_v1.ProductosView.as_view(), name='productos'),
    path('productos/stock/', views_v1.StockView.as_view(), name='stock'),
    path('inventario/', views_v1.InventarioView.as_view(), name='inventario'),

    # Rol Proveedor: solicitudes de transferencia de productos
    path('solicitudes-productos/', views_v1.SolicitudesView.as_view(), name='solicitudes'),
    path('solicitudes-productos/<int:pk>/', views_v1.SolicitudDetalleView.as_view(), name='solicitud_detalle'),
]
