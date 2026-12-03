#!/usr/bin/env python3
"""Genera ferris.json con los horarios de los ferris Cozumel <-> Playa del Carmen.

- Winjet: se lee de su página oficial https://winjet.mx/horarios/ (horarios del día).
- Ultramar y Xcaret Xailing: horarios de referencia escritos abajo (ok: 0 = por confirmar)
  hasta tener una fuente que se pueda leer.

Si la página de Winjet falla o cambia de formato, se conservan los horarios de Winjet de la
versión anterior de ferris.json (o los de referencia).

Formato:
  {"actualizado": "...Z", "ops": [{"n": nombre, "c": color, "d": minutos de cruce,
    "u": página, "ok": 1|0, "fecha": "AAAA-MM-DD" (si se leyó de la fuente),
    "cz": ["07:00", ...] salidas de Cozumel, "pdc": [...] salidas de Playa del Carmen}]}

Uso: python3 -I ferris.py
"""
import datetime, html, json, re, urllib.request

URL_WINJET = "https://winjet.mx/horarios/"

REFERENCIA = [
    {"n": "Ultramar", "c": "#ff4fa3", "d": 40, "u": "https://www.ultramarferry.com/", "ok": 0,
     "cz": ["%02d:00" % h for h in range(6, 23)], "pdc": ["%02d:00" % h for h in range(7, 24)]},
    {"n": "Xcaret Xailing", "c": "#ffd84a", "d": 45, "u": "https://www.xcaret.com/es/xailing/ferry-cozumel/", "ok": 0,
     "cz": ["%02d:30" % h for h in range(7, 21)], "pdc": ["%02d:30" % h for h in range(8, 22)]},
    {"n": "Winjet", "c": "#2de2e6", "d": 40, "u": "https://winjet.mx/horarios/", "ok": 0,
     "cz": ["07:00", "09:00", "11:00", "13:00", "15:00", "17:00", "19:00", "21:00"],
     "pdc": ["08:00", "10:00", "12:00", "14:00", "16:00", "18:00", "20:00", "22:00"]},
]


def descargar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (horarios-cozumel)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def leer_winjet():
    """Devuelve (fecha, salidas_cozumel, salidas_playa) de las tablas de la página."""
    s = descargar(URL_WINJET)
    tablas = re.findall(r'<table class="wj-horarios-ssr">(.*?)</table>', s, re.S)
    cz, pdc, fecha = None, None, None
    for t in tablas:
        cap = html.unescape(re.sub(r"<[^>]+>", "", (re.search(r"<caption>(.*?)</caption>", t, re.S) or [None, ""])[1]))
        m = re.search(r"(\d{2})-(\d{2})-(\d{4})", cap)
        if m:
            fecha = f"{m[3]}-{m[2]}-{m[1]}"
        horas = []
        for fila in re.findall(r"<tr>(.*?)</tr>", t, re.S):
            celdas = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, re.S)]
            if len(celdas) >= 2 and re.fullmatch(r"\d{2}:\d{2}", celdas[0]):
                horas.append((celdas[0], celdas[1].lower()))
        if not horas:
            continue
        origen = horas[0][1]
        lista = sorted({h for h, _ in horas})
        if origen.startswith("cozumel"):
            cz = lista
        elif origen.startswith("playa"):
            pdc = lista
    if not cz or not pdc or not fecha:
        raise ValueError("no encontré las dos tablas de horarios de Winjet")
    for lista in (cz, pdc):
        if not (3 <= len(lista) <= 40):
            raise ValueError(f"número de salidas raro en Winjet: {len(lista)}")
    return fecha, cz, pdc


def main():
    try:
        with open("ferris.json", encoding="utf-8") as fh:
            anterior = {o["n"]: o for o in json.load(fh).get("ops", [])}
    except (OSError, ValueError):
        anterior = {}
    ops = []
    for ref in REFERENCIA:
        ops.append(dict(anterior.get(ref["n"], ref)) if ref["n"] == "Winjet" else dict(ref))
    try:
        fecha, cz, pdc = leer_winjet()
        w = next(o for o in ops if o["n"] == "Winjet")
        w.update({"ok": 1, "fecha": fecha, "cz": cz, "pdc": pdc, "u": URL_WINJET})
        print(f"Winjet {fecha}: {len(cz)} salidas de Cozumel, {len(pdc)} de Playa del Carmen")
    except Exception as e:  # la página falló: se queda lo anterior
        print(f"AVISO Winjet: {e}; se conservan los horarios anteriores")
    datos = {"actualizado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "ops": ops}
    with open("ferris.json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")


if __name__ == "__main__":
    main()
