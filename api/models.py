from django.db import models


class BitacoraIntegracion(models.Model):
    """
    Registro persistente de cada intercambio con la bodega aliada (Evaluación 4).

    - 'entrante': la bodega aliada consumió nuestros endpoints /api/v1/ (rol Proveedor).
    - 'saliente': nosotros consumimos los endpoints /api/v1/ de la bodega aliada (rol Cliente).
    """
    DIRECCIONES = [
        ('entrante', 'Entrante (Proveedor)'),
        ('saliente', 'Saliente (Cliente)'),
    ]

    # Largo máximo de los textos guardados, para que la bitácora no crezca sin control
    LARGO_MAXIMO_TEXTO = 2000

    direccion = models.CharField(max_length=10, choices=DIRECCIONES, verbose_name='Dirección')
    servicio = models.CharField(max_length=120, verbose_name='Servicio')
    sistema_remoto = models.CharField(max_length=150, verbose_name='Sistema Remoto')
    payload_enviado = models.TextField(blank=True, verbose_name='Payload Enviado')
    codigo_http = models.IntegerField(verbose_name='Código HTTP')
    respuesta_resumen = models.TextField(blank=True, verbose_name='Resumen de Respuesta')
    exitoso = models.BooleanField(default=True, verbose_name='Exitoso')
    fecha = models.DateTimeField(auto_now_add=True, verbose_name='Fecha')

    class Meta:
        verbose_name = 'Bitácora de Integración'
        verbose_name_plural = 'Bitácora de Integración'
        ordering = ['-fecha']

    def __str__(self):
        return f'[{self.direccion}] {self.servicio} -> {self.codigo_http}'

    @classmethod
    def registrar(cls, direccion, servicio, sistema_remoto, codigo_http,
                  payload='', respuesta='', exitoso=None):
        """
        Crea un registro recortando los textos largos.
        Si no se indica 'exitoso', se considera exitoso todo código 2xx.
        """
        if exitoso is None:
            exitoso = 200 <= codigo_http < 300
        return cls.objects.create(
            direccion=direccion,
            servicio=servicio[:120],
            sistema_remoto=str(sistema_remoto)[:150],
            payload_enviado=str(payload)[:cls.LARGO_MAXIMO_TEXTO],
            codigo_http=codigo_http,
            respuesta_resumen=str(respuesta)[:cls.LARGO_MAXIMO_TEXTO],
            exitoso=exitoso,
        )
