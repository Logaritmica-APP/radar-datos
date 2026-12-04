"""Precios rápidos (cada 30 minutos): criptoactivos y monedas (CoinGecko) y petróleo (PrecioPetroleo.net).
Escribe rapido.json, que las apps leen junto con radar.json para mostrar el precio del momento ("parcial").
Los cierres oficiales los sigue fijando el recolector principal (3 veces al día). Solo usa la biblioteca estándar."""
import html
import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone

UA = {"User-Agent": "Mozilla/5.0 (radar-datos; precios rapidos)"}
CG = "CoinGecko · prueba"
PP = "PrecioPetroleo.net · prueba"


def leer(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode("utf-8", "ignore")


def ecuador(dt_utc):
    t = dt_utc - timedelta(hours=5)
    return t.date().isoformat(), t.strftime("%H:%M")


def cripto(ahora):
    d = json.loads(leer("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd"
                        "&include_last_updated_at=true"))
    out = {}
    for ind, cid in (("btc", "bitcoin"), ("eth", "ethereum")):
        if cid in d and "usd" in d[cid]:
            cuando = datetime.fromtimestamp(d[cid].get("last_updated_at") or ahora.timestamp(), timezone.utc)
            f, h = ecuador(cuando)
            out[ind] = {"v": d[cid]["usd"], "fecha": f, "hora": h, "fuente": CG}
    return out


def monedas(ahora):
    r = json.loads(leer("https://api.coingecko.com/api/v3/exchange_rates"))["rates"]
    usd = r["usd"]["value"]
    f, h = ecuador(ahora)
    out = {"eurusd": usd / r["eur"]["value"], "usdeur": r["eur"]["value"] / usd}
    for m in ("cny", "inr", "jpy", "krw", "brl"):
        out["usd" + m] = r[m]["value"] / usd
    return {k: {"v": round(v, 6), "fecha": f, "hora": h, "fuente": CG} for k, v in out.items()}


DIAS = {"lunes": 0, "martes": 1, "miércoles": 2, "miercoles": 2, "jueves": 3, "viernes": 4, "sábado": 5, "sabado": 5,
        "domingo": 6}


def petroleo(ahora):
    t = leer("https://www.preciopetroleo.net/")
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", t))))
    out = {}
    hoy_cita = (ahora + timedelta(hours=1)).date()   # la página da la hora en UTC+1
    for ind, nombre in (("brent", "Brent"), ("wti", "WTI")):
        m = re.search(r"(?i)precio " + nombre + r"\b[^.]{0,80}?(?:sube|baja|se mantiene)[^.]{0,30}?\ba ([\d.,]+) US D[oó]lares", t)
        cita = re.findall(r"(?i)\bEl (lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo), a las (\d{1,2}):(\d{2})",
                          t[:m.start()]) if m else []
        if not m or not cita:
            continue
        dia, hh, mm = cita[-1]
        fecha_cita = hoy_cita - timedelta(days=(hoy_cita.weekday() - DIAS[dia.lower()]) % 7)
        cuando = datetime(fecha_cita.year, fecha_cita.month, fecha_cita.day, int(hh), int(mm), tzinfo=timezone.utc) - timedelta(hours=1)
        f, h = ecuador(cuando)
        out[ind] = {"v": float(m.group(1).replace(".", "").replace(",", ".")), "fecha": f, "hora": h, "fuente": PP}
    return out


def main():
    ahora = datetime.now(timezone.utc)
    precios, errores = {}, {}
    for nombre, fn in (("cripto", cripto), ("monedas", monedas), ("petroleo", petroleo)):
        try:
            precios.update(fn(ahora))
        except Exception as e:   # una fuente caída no impide publicar las demás
            errores[nombre] = str(e)[:200]
    try:
        anterior = json.load(open("rapido.json", encoding="utf-8"))["precios"]
    except Exception:
        anterior = {}
    for k, v in anterior.items():   # si una fuente falló, se conserva su último precio
        precios.setdefault(k, v)
    salida = {"generado": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"), "precios": precios, "errores": errores}
    with open("rapido.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps(salida, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
