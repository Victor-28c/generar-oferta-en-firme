"""
calculos.py — Las cuentas de la oferta en firme.

No dibuja nada ni pide datos: recibe las entradas y devuelve los resultados,
los bloqueos (no se puede generar la oferta) y las alertas (se puede, pero hay
que revisarla).

Cada cuenta (cada NIU) es un usuario de la comunidad: se calcula por separado
(80 % de su mes de menor consumo, su precio, su ahorro y su PDE) y al final se
suman los totales del cliente.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from formato import num, pesos, porc

# =========================================================
# PARÁMETROS (política comercial y regulación)
# =========================================================

COBERTURA = 0.80            # parte del mes de menor consumo que se le asigna a cada cuenta
TASA_CONTRIBUCION = 0.20    # contribución de solidaridad (comerciales, industriales, estratos 5 y 6)
PDE_MAXIMO = 0.099          # la norma pide < 10 % por usuario (Art. 20 num. 1, Res. CREG 101 072 de 2025); cada cuenta es un usuario
CONSUMO_MINIMO_KWH = 4_500  # por debajo de esto no se cotiza (RN-011)
UMBRAL_MES_ATIPICO = 0.60   # mes más bajo < 60 % del promedio -> revisar si fue puntual
AHORRO_MINIMO = 0.10        # ahorro mínimo aceptable por kWh para el usuario
PISO_PRECIO = 641.61        # $/kWh: precio de la comunidad con el que el vehículo gana el mínimo (Excel)

# NOTA: algunos valores de la oferta (por ejemplo el descuento y el precio por kWh)
# los podrá editar el asesor comercial en el CRM antes de enviar la oferta al cliente.
# Eso no se hace en esta app: aquí se calcula la propuesta inicial.


@dataclass
class Cuenta:
    """Una cuenta (un NIU) del cliente."""
    consumos: list[float | None]   # 12 meses, del más antiguo al más reciente (kWh)
    meses: list[str]               # etiqueta de cada mes, en el mismo orden
    cu: float                      # costo unitario de su comercializador para esta cuenta ($/kWh)

    # CONTRIBUCIÓN: esta variable se llena al escanear la factura y se confirma
    # si el usuario paga o no paga contribución. Si paga, vale 20 %; si no, vale 0.
    paga_contribucion: bool

    estrato: int | None = None     # solo residenciales
    niu: str = ""                  # para nombrar la cuenta en los mensajes


@dataclass
class Entradas:
    cuentas: list[Cuenta]
    cv: float | None               # costo de comercialización ($/kWh); es del comercializador, igual para todas las cuentas

    # Descuento sobre el CU con el que se fija el precio inicial (lo elige el asesor).
    # Es el mismo para todas las cuentas; el precio cambia si el CU de cada cuenta es distinto.
    descuento: float

    generacion_planta: float = 0.0  # kWh/mes de la planta (opcional: para el PDE y el tope de 9,9 %)


@dataclass
class ResultadoCuenta:
    etiqueta: str
    promedio: float
    mes_bajo: float
    mes_bajo_etiqueta: str
    energia_80: float              # 80 % del mes de menor consumo
    energia_garantizada: float     # "energía asignada" en la oferta: el 80 %, o menos si topa en 9,9 % de la planta
    con_tope: bool
    cobertura_promedio: float
    contribucion: float
    precio_ce: float
    total_kwh: float
    paga_hoy_kwh: float
    ahorro_kwh: float
    ahorro_pct_kwh: float
    ahorro_mes: float
    ahorro_anio: float
    pde: float | None


@dataclass
class Resultados:
    cuentas: list[ResultadoCuenta] = field(default_factory=list)
    energia_garantizada: float = 0.0   # suma de todas las cuentas
    ahorro_mes: float = 0.0
    ahorro_anio: float = 0.0
    precio_min: float = 0.0
    precio_max: float = 0.0
    pde_total: float | None = None     # suma de los PDE de las cuentas del cliente

    @property
    def precio_unico(self) -> bool:
        return abs(self.precio_max - self.precio_min) < 0.005


def _nombre(i: int, c: Cuenta, varias: bool) -> str:
    if not varias:
        return ""
    return f"Cuenta {i + 1}" + (f" (NIU {c.niu})" if c.niu else "")


def calcular_cuenta(c: Cuenta, cv: float, descuento: float, generacion: float,
                    etiqueta: str) -> tuple[list[str], list[str], ResultadoCuenta | None]:
    """Cálculo de UNA cuenta. Devuelve (bloqueos, alertas, resultado)."""
    pre = f"{etiqueta}: " if etiqueta else ""
    bloqueos: list[str] = []
    alertas: list[str] = []

    if len(c.consumos) != 12 or any((x is None or x <= 0) for x in c.consumos):
        bloqueos.append(pre + "faltan meses de consumo: se necesitan los 12, todos mayores que 0.")
    if not c.cu or c.cu <= 0:
        bloqueos.append(pre + "falta el CU.")
    elif cv is not None and cv >= c.cu:
        bloqueos.append(pre + "el Cv tiene que ser menor que el CU.")
    if bloqueos:
        return bloqueos, alertas, None

    # ---------- Consumo ----------
    promedio = sum(c.consumos) / 12
    mes_bajo = min(c.consumos)
    mes_bajo_etiqueta = c.meses[c.consumos.index(mes_bajo)]

    # ---------- Energía asignada: el 80 % del mes de menor consumo ----------
    energia_80 = mes_bajo * COBERTURA
    energia = energia_80
    con_tope = False
    pde = None
    if generacion:
        tope = PDE_MAXIMO * generacion
        if energia_80 > tope:
            # El PDE de una cuenta no puede llegar a 10 %: se asigna el tope (menos del 80 %).
            energia, con_tope = tope, True
        pde = energia / generacion

    # ---------- Precio ----------
    # PRECIO POR kWh QUE SE LE VENDE AL USUARIO.
    # Este valor lo puede ajustar el asesor en el CRM antes de enviar la oferta
    # (por dentro sale de un descuento sobre el CU de su comercializador).
    precio_ce = c.cu * (1 - descuento) - cv

    total_kwh = precio_ce + cv                 # además del precio, sigue pagando el Cv a su comercializador
    contribucion = TASA_CONTRIBUCION if c.paga_contribucion else 0.0
    paga_hoy_kwh = c.cu * (1 + contribucion)

    # ---------- Ahorro ----------
    # Ahorro por kWh = lo que paga hoy − (precio + Cv) = CU × (contribución + descuento)
    ahorro_kwh = paga_hoy_kwh - total_kwh
    ahorro_pct_kwh = ahorro_kwh / paga_hoy_kwh
    ahorro_mes = energia * ahorro_kwh
    ahorro_anio = ahorro_mes * 12

    if ahorro_kwh <= 0:
        bloqueos.append(pre + "con ese precio el usuario no ahorra: paga lo mismo o más que hoy.")
        return bloqueos, alertas, None

    # ---------- Restricciones que piden revisión ----------
    if promedio < CONSUMO_MINIMO_KWH:
        alertas.append(pre + f"consumo promedio de {num(promedio)} kWh/mes, menor a {num(CONSUMO_MINIMO_KWH)} (RN-011): el asesor decide si se cotiza.")
    if mes_bajo < UMBRAL_MES_ATIPICO * promedio:
        alertas.append(pre + "mes atípico: el mes más bajo es menos del 60 % del promedio. Revisar si fue puntual o es temporada.")
    if c.estrato in (1, 2, 3):
        alertas.append(pre + "estratos 1, 2 y 3 tienen subsidio: hoy pagan menos que el CU y el ahorro calculado queda inflado.")
    if precio_ce < PISO_PRECIO:
        alertas.append(pre + f"el precio de la comunidad ({pesos(precio_ce, 2)}) queda bajo el piso del vehículo ({pesos(PISO_PRECIO, 2)}).")
    if ahorro_pct_kwh < AHORRO_MINIMO:
        alertas.append(pre + f"el usuario ahorra solo {porc(ahorro_pct_kwh)} por kWh; el mínimo aceptable es {porc(AHORRO_MINIMO, 0)}.")
    if con_tope:
        alertas.append(pre + f"el 80 % del mes más bajo ({num(energia_80)} kWh) daría un PDE de {porc(energia_80 / generacion, 2)}. "
                       f"Se asigna el tope de {porc(PDE_MAXIMO)} de la planta: {num(energia)} kWh/mes (menos del 80 %).")

    return bloqueos, alertas, ResultadoCuenta(
        etiqueta=etiqueta or "Cuenta 1",
        promedio=promedio,
        mes_bajo=mes_bajo,
        mes_bajo_etiqueta=mes_bajo_etiqueta,
        energia_80=energia_80,
        energia_garantizada=energia,
        con_tope=con_tope,
        cobertura_promedio=energia / promedio,
        contribucion=contribucion,
        precio_ce=precio_ce,
        total_kwh=total_kwh,
        paga_hoy_kwh=paga_hoy_kwh,
        ahorro_kwh=ahorro_kwh,
        ahorro_pct_kwh=ahorro_pct_kwh,
        ahorro_mes=ahorro_mes,
        ahorro_anio=ahorro_anio,
        pde=pde,
    )


def calcular(e: Entradas) -> tuple[list[str], list[str], Resultados | None]:
    """Calcula todas las cuentas y suma. Devuelve (bloqueos, alertas, resultados).
    Con bloqueos no hay resultados."""
    bloqueos: list[str] = []
    alertas: list[str] = []

    if not e.cuentas:
        return ["Agrega al menos una cuenta."], alertas, None
    if e.cv is None:
        bloqueos.append("Falta el Cv (costo de comercialización).")
    elif e.cv < 0:
        bloqueos.append("El Cv no puede ser negativo.")
    if not 0 <= e.descuento < 1:
        bloqueos.append("El descuento tiene que estar entre 0 % y menos de 100 %.")
    if bloqueos:
        return bloqueos, alertas, None

    varias = len(e.cuentas) > 1
    r = Resultados()
    for i, c in enumerate(e.cuentas):
        b, a, rc = calcular_cuenta(c, e.cv, e.descuento, e.generacion_planta, _nombre(i, c, varias))
        bloqueos += b
        alertas += a
        if rc:
            r.cuentas.append(rc)
    if bloqueos:
        return bloqueos, alertas, None

    # ---------- Totales del cliente: se suma cuenta por cuenta ----------
    r.energia_garantizada = sum(x.energia_garantizada for x in r.cuentas)
    r.ahorro_mes = sum(x.ahorro_mes for x in r.cuentas)
    r.ahorro_anio = sum(x.ahorro_anio for x in r.cuentas)
    r.precio_min = min(x.precio_ce for x in r.cuentas)
    r.precio_max = max(x.precio_ce for x in r.cuentas)
    if e.generacion_planta:
        r.pde_total = sum(x.pde for x in r.cuentas)
        if r.pde_total > 1:
            # No bloquea: el asesor decide (por ejemplo, repartir sus cuentas entre dos comunidades).
            # En una sola comunidad no cabe: todos los PDE de la comunidad deben sumar 100 % (Art. 19).
            alertas.append(f"La suma de los PDE asignados a este cliente da más de 100 % ({porc(r.pde_total)}). "
                           "En una sola comunidad no cabe: decide, por ejemplo, repartir sus cuentas entre dos comunidades.")

    return bloqueos, alertas, r
