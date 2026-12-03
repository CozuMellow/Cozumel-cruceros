# Horarios de cruceros en Cozumel

Datos públicos que usa la guía **Cozumel Like a Local** (CozuMellow) en su herramienta *Cruise Ships Tool*.

- `cruceros.json`: escalas de cruceros en Cozumel del mes actual y los dos siguientes.
- `actualizar.py`: programa que genera `cruceros.json` combinando dos fuentes:
  - [APIQROO](https://servicios.apiqroo.com.mx/programacion/) (Administración Portuaria Integral de Quintana Roo), **oficial**:
    publica los próximos ~5 días, con la terminal real, los horarios del puerto (ETA/ETD) y el estado (programado, arribado, cancelado).
  - [CruiseTimetables.com](https://www.cruisetimetables.com/) para los días que APIQROO aún no publica (hasta 3 meses).

- `ferris.py`: horarios de los ferris Cozumel ↔ Playa del Carmen para la herramienta *Ferris*; se guardan en
  `cruceros.json` → `"ferris"`. Winjet se lee de su página oficial ([winjet.mx/horarios](https://winjet.mx/horarios/));
  Ultramar: horario transcrito de la imagen oficial de su página; cada día se revisa que la imagen no haya cambiado
  (si cambió, queda `"ok": 0` = por confirmar y aparece «AVISO Ultramar»: hay que transcribir la nueva en `ferris.py`).
  Xcaret Xailing: horario de referencia (`"ok": 0`); su página bloquea las lecturas desde servidores.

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
