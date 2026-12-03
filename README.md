# Cozumel Like a Local: datos públicos

Datos públicos que usa la app **Cozumel Like a Local** (CozuMellow):

- `guia/`: la guía publicada. La app revisa `guia/version.json` al abrirse y, si hay una versión nueva,
  descarga `guia/index.html` (comprobando su SHA-256) y la muestra la siguiente vez que se abre.
  Se publica con `herramientas/publicar_guia.py` del repositorio de la app.
- `cruceros.json` y `actualizar.py`: horarios de cruceros para la herramienta *Cruise Ships Tool* (detalles abajo).

## Horarios de cruceros

- `cruceros.json`: escalas de cruceros en Cozumel del mes actual y los dos siguientes.
- `actualizar.py`: programa que genera `cruceros.json` combinando dos fuentes:
  - [APIQROO](https://servicios.apiqroo.com.mx/programacion/) (Administración Portuaria Integral de Quintana Roo), **oficial**:
    publica los próximos ~5 días, con la terminal real, los horarios del puerto (ETA/ETD) y el estado (programado, arribado, cancelado).
  - [CruiseTimetables.com](https://www.cruisetimetables.com/) para los días que APIQROO aún no publica (hasta 3 meses).

Una tarea programada de Claude ejecuta `actualizar.py` todos los días y sube el resultado.

## Formato

```json
{
  "actualizado": "2026-12-03T01:00:00Z",
  "oficial_hasta": "2026-12-06",
  "fechas": {
    "2026-12-04": [["Norwegian Epic", "Norwegian", "0930", "1900", "Puerta Maya", "p"]],
    "2026-12-20": [["Norwegian Escape", "Norwegian", "0700", "1800", null, ""]]
  }
}
```

Cada escala es `[barco, naviera, llegada, salida, terminal, estado]`.
La terminal y el estado (`p` programado, `a` arribado, `c` cancelado) solo vienen en los días con datos de APIQROO. Las horas van en formato 24 h (`HHMM`) y en hora local de Cozumel.
`"n/a"` significa sin dato (por ejemplo, cuando el barco pasa la noche en el puerto).

Los horarios pueden cambiar; confírmalos con la naviera.
