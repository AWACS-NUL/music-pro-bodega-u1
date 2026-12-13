from django.contrib import admin

from .models import BitacoraIntegracion


@admin.register(BitacoraIntegracion)
class BitacoraIntegracionAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'direccion', 'servicio', 'sistema_remoto', 'codigo_http', 'exitoso')
    list_filter = ('direccion', 'exitoso')
    search_fields = ('servicio', 'sistema_remoto')
    list_per_page = 25
