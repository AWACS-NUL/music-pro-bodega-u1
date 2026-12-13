from rest_framework import serializers

from bodega.models import Producto


class ProductoAPISerializer(serializers.ModelSerializer):
    """
    Serializador de Producto para la API interna /api/v0/.

    - Los campos reales del modelo (codigo, precio_unitario, stock_actual) son los
      que se escriben en POST/PUT/PATCH.
    - 'sku', 'precio' y 'stock' son alias de solo lectura para que el frontend
      y la bodega aliada usen nombres más comunes.
    - 'categoria_nombre' y 'marca_nombre' evitan que el cliente tenga que pedir
      la categoría o la marca por separado (vienen del select_related de la vista).
    """

    # Alias de solo lectura (source apunta al campo real del modelo)
    sku = serializers.CharField(source='codigo', read_only=True)
    precio = serializers.IntegerField(source='precio_unitario', read_only=True)
    stock = serializers.IntegerField(source='stock_actual', read_only=True)

    # Nombres legibles de las relaciones
    categoria_nombre = serializers.CharField(source='categoria.nombre', read_only=True)
    marca_nombre = serializers.CharField(source='marca.nombre', read_only=True)

    class Meta:
        model = Producto
        fields = [
            'id',
            'codigo', 'sku',
            'nombre',
            'categoria', 'categoria_nombre',
            'marca', 'marca_nombre',
            'proveedor_principal',
            'ubicacion',
            'precio_unitario', 'precio',
            'stock_actual', 'stock',
            'stock_minimo',
        ]
        read_only_fields = ['id']

    def validate_precio_unitario(self, valor):
        if valor is None or valor <= 0:
            raise serializers.ValidationError('El precio debe ser mayor a 0.')
        return valor

    def validate_stock_actual(self, valor):
        if valor < 0:
            raise serializers.ValidationError('El stock no puede ser negativo.')
        return valor

    def validate_stock_minimo(self, valor):
        if valor < 0:
            raise serializers.ValidationError('El stock mínimo no puede ser negativo.')
        return valor
