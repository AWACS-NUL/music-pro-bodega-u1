"""
Panel web de integración con la bodega aliada (/bodega/integracion/).

Permite probar en vivo el rol CLIENTE (catálogo, stock, crear y consultar solicitudes)
y muestra los últimos 20 registros de la bitácora (entrantes y salientes).
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .cliente_v1 import ClienteBodegaAliada
from .models import BitacoraIntegracion

SISTEMA_LOCAL = 'MusicPro Bodega Central'


def leer_items(texto):
    """
    Convierte el texto del formulario (una línea por ítem con el formato 'SKU,cantidad')
    en la lista [{'sku': ..., 'cantidad': ...}] que exige el contrato.
    Devuelve (items, errores).
    """
    items, errores = [], []
    for numero, linea in enumerate(texto.splitlines(), start=1):
        linea = linea.strip()
        if not linea:
            continue
        partes = [p.strip() for p in linea.split(',')]
        if len(partes) != 2 or not partes[0] or not partes[1].isdigit() or int(partes[1]) <= 0:
            errores.append(f'Línea {numero}: use el formato SKU,cantidad (cantidad entera mayor a 0).')
            continue
        items.append({'sku': partes[0], 'cantidad': int(partes[1])})
    if not items and not errores:
        errores.append('Debe ingresar al menos un ítem.')
    return items, errores


def como_lista(data):
    """El catálogo remoto puede venir como lista o paginado ({'results': [...]})."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get('results'), list):
        return data['results']
    return []


@login_required
def integracion(request):
    contexto = {'partner_url': settings.PARTNER_API_URL}

    if request.method == 'POST':
        cliente = ClienteBodegaAliada()
        accion = request.POST.get('accion')
        resultado = None

        if accion == 'catalogo':
            resultado = cliente.listar_productos(nombre=request.POST.get('nombre', '').strip())
            if resultado['ok']:
                contexto['catalogo'] = como_lista(resultado['data'])[:100]

        elif accion == 'stock':
            sku = request.POST.get('sku', '').strip()
            if not sku:
                messages.error(request, 'Ingrese un SKU para consultar el stock remoto.')
            else:
                resultado = cliente.consultar_stock(sku)
                if resultado['ok']:
                    contexto['stock'] = resultado['data']

        elif accion == 'crear_solicitud':
            items, errores = leer_items(request.POST.get('items', ''))
            referencia = request.POST.get('referencia_externa', '').strip()
            sucursal = request.POST.get('sucursal_codigo', '').strip()
            if not referencia or not sucursal:
                errores.append('La referencia externa y el código de sucursal son obligatorios.')
            if errores:
                for e in errores:
                    messages.error(request, e)
            else:
                payload = {
                    'sistema_origen': SISTEMA_LOCAL,
                    'referencia_externa': referencia,
                    'sucursal_codigo': sucursal,
                    'observaciones': request.POST.get('observaciones', '').strip(),
                    'items': items,
                }
                resultado = cliente.crear_solicitud(payload)
                if resultado['ok']:
                    contexto['solicitud'] = resultado['data']

        elif accion == 'consultar_solicitud':
            solicitud_id = request.POST.get('solicitud_id', '').strip()
            if not solicitud_id.isdigit():
                messages.error(request, 'El ID de la solicitud debe ser un número entero.')
            else:
                resultado = cliente.consultar_solicitud(int(solicitud_id))
                if resultado['ok']:
                    contexto['solicitud'] = resultado['data']

        else:
            messages.error(request, 'Acción no reconocida.')

        if resultado is not None:
            if resultado['ok']:
                messages.success(request, f'Respuesta de la bodega aliada: HTTP {resultado["status"]}.')
            else:
                messages.error(request, resultado['error'])

        contexto['formulario'] = request.POST

    # Últimos 20 intercambios (tabla pequeña, sin relaciones: no requiere select_related)
    contexto['bitacora'] = BitacoraIntegracion.objects.order_by('-fecha')[:20]
    return render(request, 'api/integracion.html', contexto)
