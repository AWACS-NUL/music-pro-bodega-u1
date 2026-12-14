from django.urls import path

from . import views_v0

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
]
