"""
API interna v0 (Evaluación 4).

Rutas:
    POST   /api/v0/auth/login/        -> obtiene access + refresh (AllowAny)
    POST   /api/v0/auth/refresh/      -> renueva el access token (AllowAny)
    GET    /api/v0/auth/me/           -> datos del usuario autenticado
    GET    /api/v0/catalogos/         -> categorías, marcas, proveedores, ubicaciones y sucursales (máx. 100 c/u)
    GET    /api/v0/products/          -> listado paginado (25 por página), ?search=<sku o nombre>
    POST   /api/v0/products/          -> crear producto
    GET    /api/v0/products/<id>/     -> detalle
    PUT    /api/v0/products/<id>/     -> reemplazo completo
    PATCH  /api/v0/products/<id>/     -> actualización parcial
    DELETE /api/v0/products/<id>/     -> eliminar (solo is_staff)

Códigos HTTP usados: 200, 201, 204, 400, 401, 403, 404, 409.

Los endpoints de operación de la SPA (dashboard, despachos, integración y usuarios)
están en views_operacion.py para que este archivo no crezca demasiado.
"""
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from bodega.models import Categoria, Marca, Producto, Proveedor, SucursalDestino, UbicacionFisica
from .serializers import ProductoAPISerializer


# ==================== AUTENTICACIÓN JWT ====================

class LoginView(TokenObtainPairView):
    """Recibe {username, password} y retorna {access, refresh}. 401 si las credenciales fallan."""
    permission_classes = [AllowAny]


class RefreshView(TokenRefreshView):
    """Recibe {refresh} y retorna un nuevo {access}. 401 si el refresh es inválido o expiró."""
    permission_classes = [AllowAny]


def obtener_rol(usuario):
    """
    El modelo User de Django no tiene un campo 'rol', así que se deriva
    de los flags que ya usa el módulo de usuarios de la Evaluación 3.
    """
    if usuario.is_superuser:
        return 'administrador'
    if usuario.is_staff:
        return 'supervisor'
    return 'operador'


class MeView(APIView):
    """Retorna los datos del usuario dueño del token."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        usuario = request.user
        return Response({
            'id': usuario.id,
            'username': usuario.username,
            'email': usuario.email,
            'first_name': usuario.first_name,
            'last_name': usuario.last_name,
            'rol': obtener_rol(usuario),
            'is_staff': usuario.is_staff,
            'is_superuser': usuario.is_superuser,
        }, status=status.HTTP_200_OK)


# ==================== CATÁLOGOS (apoyo al frontend React) ====================

# Máximo de registros por catálogo: los <select> del formulario no necesitan más
LIMITE_CATALOGO = 100


class CatalogosView(APIView):
    """
    GET /api/v0/catalogos/: IDs y nombres de las tablas relacionadas con Producto.
    El formulario React los usa para llenar sus <select> y así enviar
    IDs válidos en categoria, marca, proveedor_principal y ubicacion (evita 400 por FK).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        categorias = Categoria.objects.order_by('nombre')[:LIMITE_CATALOGO]
        marcas = Marca.objects.order_by('nombre')[:LIMITE_CATALOGO]
        proveedores = Proveedor.objects.order_by('razon_social')[:LIMITE_CATALOGO]
        # select_related('zona') porque el nombre de la ubicación incluye el código de zona
        ubicaciones = (UbicacionFisica.objects.select_related('zona')
                       .order_by('zona__codigo_zona', 'pasillo', 'estante', 'nivel')[:LIMITE_CATALOGO])
        # Sucursales: destino de las órdenes de despacho que se crean desde la SPA
        sucursales = SucursalDestino.objects.order_by('codigo_sucursal')[:LIMITE_CATALOGO]

        return Response({
            'categorias': [{'id': c.id, 'nombre': c.nombre} for c in categorias],
            'marcas': [{'id': m.id, 'nombre': m.nombre} for m in marcas],
            'proveedores': [{'id': p.id, 'nombre': p.razon_social} for p in proveedores],
            'ubicaciones': [{'id': u.id, 'nombre': str(u)} for u in ubicaciones],
            'sucursales': [
                {'id': s.id, 'codigo': s.codigo_sucursal, 'nombre': f'{s.codigo_sucursal} - {s.nombre}'}
                for s in sucursales
            ],
        }, status=status.HTTP_200_OK)


# ==================== CRUD PRODUCTOS ====================

def productos_base():
    """
    Consulta base: select_related trae categoría, marca, proveedor y ubicación
    en el mismo JOIN (evita N+1). order_by('id') da un orden estable para paginar.
    """
    return Producto.objects.select_related(
        'categoria', 'marca', 'proveedor_principal', 'ubicacion'
    ).order_by('id')


class ProductoListCreateView(APIView):
    """GET lista paginada (200) / POST crea un producto (201 o 400)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        productos = productos_base()

        # Buscador opcional: SKU exacto (usa el índice UNIQUE) o parte del nombre
        busqueda = request.query_params.get('search', '').strip()
        if busqueda:
            productos = productos.filter(Q(codigo__iexact=busqueda) | Q(nombre__icontains=busqueda))

        paginador = PageNumberPagination()  # usa PAGE_SIZE = 25 de settings
        pagina = paginador.paginate_queryset(productos, request, view=self)
        serializer = ProductoAPISerializer(pagina, many=True)
        return paginador.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = ProductoAPISerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductoDetailView(APIView):
    """GET (200/404), PUT (200/400), PATCH (200/400), DELETE (204/403/409)."""
    permission_classes = [IsAuthenticated]

    def obtener_producto(self, pk):
        # Lanza Http404 si no existe; DRF lo convierte en {"detail": ...} con status 404
        return get_object_or_404(productos_base(), pk=pk)

    def get(self, request, pk):
        producto = self.obtener_producto(pk)
        serializer = ProductoAPISerializer(producto)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request, pk):
        producto = self.obtener_producto(pk)
        serializer = ProductoAPISerializer(producto, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk):
        producto = self.obtener_producto(pk)
        serializer = ProductoAPISerializer(producto, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        # Solo el personal (is_staff) puede eliminar productos
        if not request.user.is_staff:
            return Response(
                {'detail': 'No tiene permisos para eliminar productos.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        producto = self.obtener_producto(pk)
        try:
            producto.delete()
        except ProtectedError:
            # DetalleDespacho.producto usa on_delete=PROTECT
            return Response(
                {'detail': 'El producto tiene despachos asociados y no puede eliminarse.'},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
