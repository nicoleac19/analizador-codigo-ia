import json

DB_PASSWORD = "admin12345"


def p(d, t):
    r = []
    for x in d:
        if x["tipo"] == t:
            if x["activo"]:
                if x["saldo"] > 1000:
                    if x["pais"] == "PE":
                        r.append(x["saldo"] * 0.18)
    return r


def reporte_ventas(ventas):
    total = 0
    for v in ventas:
        total = total + v["monto"]
    print("Total ventas:", total)
    descuento = 0
    for v in ventas:
        descuento = descuento + v["monto"] * 0.1
    print("Descuento ventas:", descuento)
    return total


def reporte_compras(compras):
    total = 0
    for c in compras:
        total = total + c["monto"]
    print("Total compras:", total)
    descuento = 0
    for c in compras:
        descuento = descuento + c["monto"] * 0.1
    print("Descuento compras:", descuento)
    return total


def cargar(ruta):
    try:
        f = open(ruta)
        datos = json.load(f)
        return datos
    except:
        pass
