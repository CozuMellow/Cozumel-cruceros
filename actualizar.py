#!/usr/bin/env python3
"""Genera cruceros.json con los horarios de cruceros en Cozumel, combinando dos fuentes:

1. APIQROO (Administración Portuaria Integral de Quintana Roo), fuente oficial.
   Publica solo los próximos ~5 días, pero con la terminal real, los horarios
   oficiales del puerto (ETA/ETD) y el estado: programado, arribado o cancelado.
2. CruiseTimetables.com, para los días que APIQROO todavía no publica (hasta 3 meses).

Formato de cada escala en "fechas":
  [barco, naviera, llegada "HHMM", salida "HHMM", terminal, estado]
  - terminal: solo con datos de APIQROO (si no, null)
  - estado:   "a" arribado, "c" cancelado, "p" programado (APIQROO); "" sin dato
  - "n/a" en una hora significa sin dato (p. ej. el barco pasa la noche en el puerto)

Los días ya pasados del mes actual se conservan de la versión anterior de cruceros.json.
Si una fuente falla, se mantienen los datos anteriores de esos días.

Los ferris a Playa del Carmen están en el repositorio cozumel-ferris.

Uso:  python3 actualizar.py            -> mes actual + 2 meses siguientes
      python3 actualizar.py 2027-01 3  -> 3 meses desde enero 2027
"""
import datetime, html, json, re, sys, urllib.request
from zoneinfo import ZoneInfo

MESES = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
URL_CTT = "https://www.cruisetimetables.com/cozumelmexicoschedule-{m}{y}.html"
URL_API = ("https://servicios.apiqroo.com.mx/programacion/controller.php"
           "?anio={y}&mes={m:02d}&status=0&doAction=arribos.history.get")

# Nombres de naviera tal como los muestra la guía
NAVIERAS = {
    "Norwegian Cruise Line": "Norwegian", "Royal Caribbean Cruises": "Royal Caribbean",
    "Royal Caribbean International": "Royal Caribbean", "Carnival Cruise Line": "Carnival",
    "Carnival Cruises": "Carnival", "Celebrity Cruises": "Celebrity", "MSC Cruises": "MSC",
    "Princess Cruises": "Princess", "Regent Seven Seas Cruises": "Regent Seven Seas",
    "Oceania Cruises": "Oceania", "Viking Ocean Cruises": "Viking", "Viking Cruises": "Viking",
}
# Para barcos que solo aparecen en APIQROO (no dice la naviera): se deduce del nombre
NAVIERA_POR_NOMBRE = [
    (r"^carnival ", "Carnival"), (r"^norwegian ", "Norwegian"), (r" of the seas$", "Royal Caribbean"),
    (r"^celebrity ", "Celebrity"), (r"^msc ", "MSC"), (r"^disney ", "Disney Cruise Line"),
    (r"princess$", "Princess"), (r"^viking ", "Viking"), (r"^margaritaville", "Margaritaville At Sea"),
    (r"^seven seas ", "Regent Seven Seas"), (r"^queen ", "Cunard Line"), (r"^mein schiff", "TUI Cruises"),
    (r"^explora ", "Explora Journeys"), (r"lady$", "Virgin Voyages"),
]
TERMINALES = {"SSA MEXICO": "International Pier (SSA)", "PUERTA MAYA": "Puerta Maya",
              "PUNTA LANGOSTA": "Punta Langosta"}
ESTADOS = {"green": "a", "red": "c", "yellow": "p"}


def descargar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (cozumel-cruceros)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def clave_barco(nombre):
    n = re.sub(r"^(m/s|m/v|ms|mv)\s+", "", nombre.strip().lower())
    return re.sub(r"[^a-z0-9]", "", n)


def hora_ctt(t):
    """'0900' -> '0900', '8am' -> '0800', '11:15am' -> '1115', '12pm' -> '1200'. Otro texto -> 'n/a'."""
    m24 = re.fullmatch(r"([01]\d|2[0-3])([0-5]\d)", t.strip())
    if m24:                               # formato nuevo: '0900'
        return m24.group(1) + m24.group(2)
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", t.strip().lower())
    if not m:
        return "n/a"
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    return f"{h % 12 + (12 if ap == 'pm' else 0):02d}{mi:02d}"


def hora_api(t):
    """'06:30' -> '0630'. Otro texto -> 'n/a'."""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", t.strip())
    return f"{int(m.group(1)):02d}{m.group(2)}" if m else "n/a"


# ---------- CruiseTimetables ----------
def leer_ctt(anio, mes):
    pagina = descargar(URL_CTT.format(m=MESES[mes - 1], y=anio))
    fechas, dia = {}, None
    for bloque in pagina.split("<div class='psovde-listing'")[1:]:
        d = re.search(r"class='psovde-day'>\s*(?:[A-Za-z]{3}\s+(\d{1,2}))?", bloque)
        if d and d.group(1):
            dia = int(d.group(1))
        barco = re.search(r"class='psovde-ship'>\s*<a[^>]*>([^<]+)</a>", bloque)
        logo = re.search(r"<img[^>]*alt='([^']*)'", bloque)
        horas = re.search(r"class='psovde-times'>\s*([^<]*)</div>", bloque)
        if not (dia and barco):
            continue
        texto = horas.group(1).strip().lower() if horas else ""
        nuevo = re.fullmatch(r"(?:a\s+(.*?))?\s*(?:\bd\s+(.*))?", texto)
        if texto and nuevo and (nuevo.group(1) or nuevo.group(2)):   # "a 0900 d 1700", "a 1800", "d 1700"
            lleg = hora_ctt(nuevo.group(1) or "")
            sal = hora_ctt(nuevo.group(2) or "")
        elif texto.startswith("arr "):      # llega y pasa la noche: "arr 6pm"
            lleg, sal = hora_ctt(texto[4:]), "n/a"
        elif texto.startswith("dep "):    # sale al día siguiente: "dep 5pm"
            lleg, sal = "n/a", hora_ctt(texto[4:])
        else:                             # "8am-4pm", "11:15am-6pm"
            partes = texto.split("-")
            lleg = hora_ctt(partes[0]) if partes[0] else "n/a"
            sal = hora_ctt(partes[1]) if len(partes) > 1 else "n/a"
        nav = re.sub(r"\s+logo$", "", html.unescape(logo.group(1)).strip(), flags=re.I) if logo else ""
        fechas.setdefault(f"{anio:04d}-{mes:02d}-{dia:02d}", []).append(
            [html.unescape(barco.group(1)).strip(), NAVIERAS.get(nav, nav), lleg, sal, None, ""])
    return fechas


# ---------- APIQROO ----------
def leer_apiqroo(anio, mes):
    pagina = descargar(URL_API.format(y=anio, m=mes))
    fechas = {}
    for fila in re.findall(r'<tr id="tr-id-\d+"[^>]*>(.*?)</tr>', pagina, re.S):
        celdas = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                  for c in re.findall(r"<td>(.*?)</td>", fila, re.S)]
        if len(celdas) < 6:
            continue
        try:
            d, m, y = (int(x) for x in celdas[3].split("/"))
        except ValueError:
            continue
        terminal = re.sub(r"^TERMINAL\s+", "", celdas[0].upper()).strip()
        icono = re.search(r"circle_(\w+)\.png", fila)
        fechas.setdefault(f"{y:04d}-{m:02d}-{d:02d}", []).append({
            "barco": celdas[2], "terminal": TERMINALES.get(terminal, terminal.title()),
            "lleg": hora_api(celdas[4]), "sal": hora_api(celdas[5]),
            "estado": ESTADOS.get(icono.group(1) if icono else "", ""),
        })
    return fechas


def nombre_bonito(nombre):
    n = re.sub(r"^(M/S|M/V|MS|MV)\s+", "", nombre.strip(), flags=re.I).title()
    return re.sub(r"\bMsc\b", "MSC", n)


def naviera_por_nombre(nombre):
    n = nombre.lower()
    for patron, nav in NAVIERA_POR_NOMBRE:
        if re.search(patron, n):
            return nav
    return ""


def mezclar_apiqroo(dia, filas_api, filas_ctt, conocidos):
    """Escalas de APIQROO con el nombre y la naviera de CruiseTimetables cuando coinciden."""
    por_clave = {clave_barco(f[0]): f for f in filas_ctt}
    salida = []
    for f in filas_api:
        k = clave_barco(f["barco"])
        ctt = por_clave.get(k)
        nombre, nav = (ctt[0], ctt[1]) if ctt else conocidos.get(k, (nombre_bonito(f["barco"]), ""))
        nav = nav or naviera_por_nombre(nombre)
        salida.append([nombre, nav, f["lleg"], f["sal"], f["terminal"], f["estado"]])
    salida.sort(key=lambda x: x[2])
    return salida


def siguiente_mes(anio, mes):
    return (anio + 1, 1) if mes == 12 else (anio, mes + 1)


def main():
    hoy = datetime.datetime.now(ZoneInfo("America/Cancun")).date()  # fecha en Cozumel
    if len(sys.argv) > 1:
        anio, mes = map(int, sys.argv[1].split("-"))
    else:
        anio, mes = hoy.year, hoy.month
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    hoy_txt, inicio_mes = hoy.isoformat(), hoy.replace(day=1).isoformat()

    try:
        with open("cruceros.json", encoding="utf-8") as fh:
            previo = json.load(fh)
    except (OSError, ValueError):
        previo = {}
    viejas = previo.get("fechas", {})
    # Partimos de lo anterior (desde el inicio del mes actual) y lo vamos reemplazando
    fechas = {d: v for d, v in viejas.items() if d >= inicio_mes}

    # 1) CruiseTimetables, mes por mes
    ctt, ok_ctt, a, m = {}, 0, anio, mes
    for _ in range(n):
        try:
            f = leer_ctt(a, m)
        except Exception as e:  # noqa: BLE001
            f = {}
            print(f"AVISO CruiseTimetables {a}-{m:02d}: {e}")
        print(f"CruiseTimetables {a}-{m:02d}: {len(f)} días, {sum(map(len, f.values()))} escalas")
        if f:
            ok_ctt += 1
            ctt.update(f)
            pref = f"{a:04d}-{m:02d}-"
            for d in [d for d in fechas if d.startswith(pref) and d >= hoy_txt]:
                del fechas[d]          # desde hoy, solo cuenta lo que dice la página ahora
            for d, v in f.items():
                if d >= hoy_txt or d not in fechas:
                    fechas[d] = v
        a, m = siguiente_mes(a, m)

    # 2) APIQROO (oficial) para los días que ya publica: mes actual y siguiente
    conocidos = {clave_barco(r[0]): (r[0], r[1]) for v in list(ctt.values()) + list(viejas.values())
                 for r in v if r[1]}
    api, ok_api, a, m = {}, 0, anio, mes
    for _ in range(2):
        try:
            f = leer_apiqroo(a, m)
            ok_api += 1
        except Exception as e:  # noqa: BLE001
            f = {}
            print(f"AVISO APIQROO {a}-{m:02d}: {e}")
        print(f"APIQROO {a}-{m:02d}: {len(f)} días, {sum(map(len, f.values()))} escalas")
        api.update(f)
        a, m = siguiente_mes(a, m)
    for d, filas in api.items():
        if d >= inicio_mes:
            fechas[d] = mezclar_apiqroo(d, filas, ctt.get(d, fechas.get(d, [])), conocidos)

    if not ok_ctt and not ok_api:
        sys.exit("ERROR: no se pudo leer ninguna fuente; cruceros.json no se modificó.")
    if not fechas:
        sys.exit("ERROR: no se encontraron barcos; las páginas pudieron cambiar de formato.")

    oficiales = sorted(d for d in api if d >= inicio_mes)
    datos = {
        "actualizado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fuentes": {
            "apiqroo": "https://servicios.apiqroo.com.mx/programacion/",
            "cruisetimetables": "https://www.cruisetimetables.com/",
        },
        "oficial_hasta": oficiales[-1] if oficiales else None,
        "fechas": dict(sorted(fechas.items())),
    }
    with open("cruceros.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"cruceros.json guardado: {len(fechas)} días; datos oficiales de APIQROO hasta {datos['oficial_hasta']}")


if __name__ == "__main__":
    main()
