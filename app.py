"""
app.py — Generador de la oferta en firme (Streamlit).

Pide a mano todos los datos de la oferta, muestra los cálculos y las alertas,
y con un botón genera el PDF. Lo que se deje vacío sale en [corchetes].

La oferta cambia según tres cosas:
  1. Persona natural o empresa.
  2. Una cuenta o varias (cada cuenta / NIU es un usuario de la comunidad).
  3. Si cada cuenta es del cliente (propietario) o arrendada (arrendatario).

Más adelante los datos saldrán de escanear las facturas y del CRM; por ahora se
escriben a mano.

NOTA: algunos valores de la oferta (por ejemplo el descuento y el precio por kWh)
los podrá editar el asesor comercial en el CRM antes de enviarla al cliente, siempre
entre el precio mínimo y el máximo de calculos.py. Eso no se hace en esta app.

Correr en local:   streamlit run app.py
"""

import datetime as dt

import pandas as pd
import streamlit as st

from calculos import (AHORRO_MINIMO, COBERTURA, PDE_MAXIMO, PISO_PRECIO, Cuenta, Entradas, bloqueos_de_precio,
                      calcular)
from formato import MESES_LARGOS, etiquetas_meses, fecha, fecha_corta, num, pesos, porc
from pdf_oferta import generar_pdf

st.set_page_config(page_title="Oferta en firme", page_icon="☀️", layout="wide")

# =========================================================
# VALORES INICIALES Y DATOS DE EJEMPLO
# =========================================================

HOY = dt.date.today()
MAX_CUENTAS = 30
TEXTOS = ["numero", "cliente", "num_doc", "rep_nombre", "rep_doc", "apoderado_nombre", "apoderado_doc",
          "tel_cliente", "correo_cliente", "comercializador", "operador",
          "comunidad", "representante", "registro_mme", "tel_rep", "correo_rep",
          "tipo_planta", "ubicacion_planta", "comercializador_ce", "entrada_operacion", "fuente_consumo",
          "compensacion", "req_al_dia", "cambio_comercializador", "costo_medidor", "oferente",
          "fecha_limite_inicio", "permanencia", "retiro", "fin_arriendo_condicion", "enlace_datos",
          "whatsapp", "correo_ce", "fecha_inicio", "asesor", "cargo_asesor", "tel_asesor", "correo_asesor"]
NUMEROS = ["kwp", "cv", "generacion_planta"]
OPCIONES = {
    "tipo_doc": ["", "CC", "CE", "PA"],
    "forma_pago": ["", "Cobro mensual de la comunidad", "En la factura del comercializador"],
}
TIPOS_USUARIO = ["", "Residencial", "Comercial", "Industrial", "Oficial"]
MEDIDORES = ["", "Convencional", "Bidireccional", "Horario", "Inteligente"]
CONTRIBUCION = ["", "Sí paga", "No paga"]
RELACION = ["Propietario", "Arrendatario"]

# Campos de cada cuenta: k{i}_<campo>
TEXTOS_CUENTA = ["niu", "sic", "dir", "prop", "fin"]


def k(i, campo):
    return f"k{i}_{campo}"


EJEMPLO = {
    "numero": "OF-2026-0001", "dias": 30,
    "tipo_persona": "Empresa", "cliente": "Lavandería Industrial Suárez S.A.S.", "num_doc": "901.234.567-8",
    "rep_nombre": "Ana María Suárez", "rep_doc": "52.123.456",
    "tel_cliente": "300 000 0000", "correo_cliente": "contacto@ejemplo.co",
    "comercializador": "Enel Colombia", "operador": "Enel Colombia",
    "comunidad": "We Club Sabana", "registro_mme": "En trámite", "tipo_planta": "Solar fotovoltaica",
    "kwp": 1000.0, "ubicacion_planta": "Mosquera", "comercializador_ce": "Enel Colombia",
    "entrada_operacion": "01/03/2027", "fuente_consumo": "tu factura y el historial de Enel",
    "mes_reciente": "Octubre", "anio_reciente": 2026,
    "cv": 130.0, "descuento": 10.0, "generacion_planta": 150000.0, "forma_pago": "Cobro mensual de la comunidad",
    "req_al_dia": "y estar al día con tu factura", "fecha_limite_inicio": "30/04/2027",
}
CUENTAS_EJEMPLO = [
    {"niu": "1234567", "dir": "Calle 10 # 20-30, Bogotá, Cundinamarca", "tipo": "Comercial", "contrib": "Sí paga",
     "medidor": "Bidireccional", "cu": 915.0, "rel": "Propietario",
     "consumos": [12500, 14000, 15200, 15000, 15600, 14800, 15400, 16000, 15500, 15800, 16100, 14100]},
    {"niu": "2345678", "dir": "Carrera 68 # 13-50, Bogotá, Cundinamarca", "tipo": "Industrial", "contrib": "No paga",
     "medidor": "Convencional", "cu": 880.0, "rel": "Propietario",
     "consumos": [6200, 6000, 5800, 6100, 6300, 6400, 6000, 5900, 6100, 6200, 6300, 6000]},
    {"niu": "3456789", "dir": "Avenida Boyacá # 50-12, Bogotá, Cundinamarca", "tipo": "Comercial", "contrib": "Sí paga",
     "medidor": "Convencional", "cu": 950.0, "rel": "Arrendatario", "prop": "Inversiones La Sabana S.A.S.",
     "fin": "31/12/2028",
     "consumos": [9000, 9200, 8800, 9100, 9400, 9300, 9000, 8900, 9100, 9200, 9500, 9100]},
]


def iniciar_cuenta(i):
    for campo in TEXTOS_CUENTA:
        st.session_state.setdefault(k(i, campo), "")
    st.session_state.setdefault(k(i, "tipo"), "")
    st.session_state.setdefault(k(i, "estrato"), 4)
    st.session_state.setdefault(k(i, "contrib"), "")
    st.session_state.setdefault(k(i, "medidor"), "")
    st.session_state.setdefault(k(i, "cu"), None)
    st.session_state.setdefault(k(i, "rel"), "Propietario")
    for m in range(12):
        st.session_state.setdefault(k(i, f"c{m}"), None)


def iniciar():
    for clave in TEXTOS:
        st.session_state.setdefault(clave, "")
    for clave in NUMEROS:
        st.session_state.setdefault(clave, None)
    for clave, opciones in OPCIONES.items():
        st.session_state.setdefault(clave, opciones[0])
    st.session_state.setdefault("tipo_persona", "Persona natural")
    st.session_state.setdefault("con_apoderado", False)
    st.session_state.setdefault("n_cuentas", 1)
    st.session_state.setdefault("emision", HOY)
    st.session_state.setdefault("dias", 30)
    st.session_state.setdefault("descuento", 10.0)
    mes_pasado = (HOY.replace(day=1) - dt.timedelta(days=1))
    st.session_state.setdefault("mes_reciente", MESES_LARGOS[mes_pasado.month - 1])
    st.session_state.setdefault("anio_reciente", mes_pasado.year)
    for i in range(int(st.session_state["n_cuentas"])):
        iniciar_cuenta(i)


def limpiar():
    for clave in list(st.session_state.keys()):
        if clave.startswith("k") and "_" in clave and clave.split("_")[0][1:].isdigit():
            del st.session_state[clave]
    for clave in TEXTOS:
        st.session_state[clave] = ""
    for clave in NUMEROS:
        st.session_state[clave] = None
    for clave, opciones in OPCIONES.items():
        st.session_state[clave] = opciones[0]
    st.session_state["tipo_persona"] = "Persona natural"
    st.session_state["con_apoderado"] = False
    st.session_state["n_cuentas"] = 1
    st.session_state.pop("pdf", None)


def _cargar(cuentas):
    limpiar()
    for clave, valor in EJEMPLO.items():
        st.session_state[clave] = valor
    st.session_state["n_cuentas"] = len(cuentas)
    for i, c in enumerate(cuentas):
        iniciar_cuenta(i)
        for campo in ("niu", "dir", "tipo", "contrib", "medidor", "cu", "rel", "prop", "fin"):
            if campo in c:
                st.session_state[k(i, campo)] = c[campo]
        for m, x in enumerate(c["consumos"]):
            st.session_state[k(i, f"c{m}")] = float(x)


def cargar_ejemplo():
    _cargar(CUENTAS_EJEMPLO[:1])


def cargar_ejemplo_varias():
    _cargar(CUENTAS_EJEMPLO)
    st.session_state["numero"] = "OF-2026-0002"


iniciar()


def opcion(etiqueta, key, opciones=None, **kw):
    return st.selectbox(etiqueta, opciones or OPCIONES[key], key=key,
                        format_func=lambda x: x or "— sin definir (sale en corchetes) —", **kw)


def numero(etiqueta, key, **kw):
    return st.number_input(etiqueta, min_value=0.0, key=key, placeholder="vacío", **kw)


# =========================================================
# BARRA LATERAL
# =========================================================

with st.sidebar:
    st.header("☀️ Oferta en firme")
    st.button("Cargar ejemplo: una cuenta", on_click=cargar_ejemplo)
    st.button("Cargar ejemplo: empresa con 3 cuentas", on_click=cargar_ejemplo_varias)
    st.button("Limpiar todo", on_click=limpiar)
    st.caption("Lo que dejes vacío sale en el PDF como [corchete] verde, para que se note qué falta.")
    st.caption(f"Parámetros fijos: energía asignada = {porc(COBERTURA, 0)} del mes más bajo de cada cuenta · "
               f"PDE máximo por cuenta {porc(PDE_MAXIMO)}.")
    st.caption(f"Precio por kWh de la comunidad: mínimo {pesos(PISO_PRECIO, 2)}; máximo, el que deja al cliente un "
               f"ahorro de al menos {porc(AHORRO_MINIMO, 0)} (cambia según el CU de cada cuenta). Por fuera de ese "
               "rango no se puede generar la oferta. Solo alguien con acceso autorizado cambia esos límites.")
    st.caption("Algunos valores (descuento, precio por kWh) los podrá editar el asesor en el CRM antes de enviar la oferta.")

st.title("Generador de la oferta en firme")
st.caption("Llena las pestañas → revisa los cálculos y alertas de abajo → genera el PDF.")

t1, t2, t3, t4, t5, t6 = st.tabs(["1. Oferta", "2. Cliente", "3. Cuentas", "4. Comunidad",
                                  "5. Tarifa y precio", "6. Condiciones y contacto"])

# ---------------- 1. Oferta ----------------
with t1:
    a, b, c = st.columns(3)
    a.text_input("Número de la oferta", key="numero", placeholder="OF-2026-0001")
    b.date_input("Fecha de emisión", key="emision", format="DD/MM/YYYY")
    c.number_input("Días de vigencia", min_value=1, max_value=365, step=1, key="dias")
    valida = st.session_state["emision"] + dt.timedelta(days=int(st.session_state["dias"]))
    st.info(f"Válida hasta el **{fecha(valida)}** (fecha de emisión + {st.session_state['dias']} días). "
            "El cliente tiene hasta esa fecha para aceptar o rechazar.")

# ---------------- 2. Cliente ----------------
with t2:
    st.caption("Estos datos salen de la factura y de los documentos del cliente.")
    st.radio("Tipo de persona", ["Persona natural", "Empresa"], key="tipo_persona", horizontal=True)
    empresa = st.session_state["tipo_persona"] == "Empresa"
    if empresa:
        a, b = st.columns(2)
        a.text_input("Razón social", key="cliente")
        b.text_input("NIT", key="num_doc")
        a, b = st.columns(2)
        a.text_input("Representante legal (según el certificado de Cámara de Comercio)", key="rep_nombre")
        b.text_input("Cédula del representante legal", key="rep_doc")
        st.checkbox("Acepta un apoderado (no el representante legal)", key="con_apoderado")
        if st.session_state["con_apoderado"]:
            a, b = st.columns(2)
            a.text_input("Nombre del apoderado", key="apoderado_nombre")
            b.text_input("Cédula del apoderado", key="apoderado_doc")
        st.caption("Documentos: certificado de Cámara de Comercio + cédula del representante legal "
                   "(y el poder, si acepta un apoderado). Listas restrictivas: la empresa y el representante legal.")
    else:
        a, b = st.columns(2)
        a.text_input("Nombre completo", key="cliente")
        with b:
            x, y = st.columns([1, 2])
            with x:
                opcion("Documento", "tipo_doc")
            y.text_input("Número de documento", key="num_doc")
        st.caption("Documentos: cédula. Listas restrictivas: la persona.")
    a, b = st.columns(2)
    a.text_input("Teléfono del cliente", key="tel_cliente")
    b.text_input("Correo del cliente", key="correo_cliente")

# ---------------- 3. Cuentas ----------------
with t3:
    st.caption("Cada cuenta (cada NIU) es un usuario de la comunidad: se calcula por separado y al final se suma. "
               "Los 12 meses salen de la factura (trae 6) y del portal del operador de red (los otros 6).")
    a, b = st.columns(2)
    a.text_input("Comercializador actual (el mismo para todas las cuentas)", key="comercializador")
    b.text_input("Operador de red (el mismo para todas las cuentas)", key="operador")
    a, b, c, e = st.columns([1, 1, 1, 2])
    a.number_input("Número de cuentas", min_value=1, max_value=MAX_CUENTAS, step=1, key="n_cuentas")
    b.selectbox("Mes más reciente", MESES_LARGOS, key="mes_reciente")
    c.number_input("Año", min_value=2020, max_value=2100, step=1, key="anio_reciente")
    e.text_input("Fuente del consumo (sale en la oferta)", key="fuente_consumo",
                 placeholder="tu factura y el historial de tu operador de red")
    meses = etiquetas_meses(MESES_LARGOS.index(st.session_state["mes_reciente"]) + 1,
                            int(st.session_state["anio_reciente"]))
    n = int(st.session_state["n_cuentas"])
    for i in range(n):
        iniciar_cuenta(i)
        titulo = f"Cuenta {i + 1}" + (f" · NIU {st.session_state[k(i, 'niu')]}" if st.session_state[k(i, 'niu')] else "")
        with st.expander(titulo, expanded=(n == 1)):
            a, b = st.columns(2)
            a.text_input("NIU (número de cuenta en la factura)", key=k(i, "niu"))
            b.text_input("Código de frontera SIC (si aplica)", key=k(i, "sic"))
            st.text_input("Dirección del predio (dirección, municipio, departamento)", key=k(i, "dir"))
            a, b, c, e = st.columns(4)
            with a:
                opcion("Tipo de usuario", k(i, "tipo"), TIPOS_USUARIO)
            if st.session_state[k(i, "tipo")] == "Residencial":
                b.number_input("Estrato", min_value=1, max_value=6, step=1, key=k(i, "estrato"))
            with c:
                # CONTRIBUCIÓN: se llena al escanear la factura y se confirma si paga o no.
                # Si paga, vale 20 %; si no, vale 0.
                opcion("¿Paga contribución? (según la factura)", k(i, "contrib"), CONTRIBUCION)
            with e:
                opcion("Tipo de medidor", k(i, "medidor"), MEDIDORES)
            a, b, c = st.columns(3)
            with a:
                numero("CU de esta cuenta ($/kWh)", k(i, "cu"), step=1.0, format="%.2f",
                       help="Sale de la factura. Puede cambiar entre cuentas (por ejemplo, por nivel de tensión).")
            b.selectbox("Relación con el predio", RELACION, key=k(i, "rel"))
            if st.session_state[k(i, "rel")] == "Arrendatario":
                c.text_input("Arriendo vigente hasta", key=k(i, "fin"), placeholder="DD/MM/AAAA")
                st.text_input("Nombre del propietario (quien firma la autorización)", key=k(i, "prop"))
                st.caption("Documentos de esta cuenta: contrato de arriendo + autorización firmada del propietario. "
                           "Acepta y firma el arrendatario.")
            for fila in (range(0, 6), range(6, 12)):
                cols = st.columns(6)
                for col, m in zip(cols, fila):
                    with col:
                        numero(f"{meses[m]} (kWh)", k(i, f"c{m}"), step=100.0, format="%.0f")

# ---------------- 4. Comunidad ----------------
with t4:
    a, b = st.columns(2)
    a.text_input("Nombre de la comunidad", key="comunidad")
    b.text_input("Registro ante el Ministerio de Minas y Energía", key="registro_mme", placeholder="Número o 'En trámite'")
    a, b, c = st.columns(3)
    a.text_input("Representante (nombre y documento)", key="representante")
    b.text_input("Teléfono del representante", key="tel_rep")
    c.text_input("Correo del representante", key="correo_rep")
    a, b, c = st.columns(3)
    a.text_input("Tipo de planta", key="tipo_planta", placeholder="Solar fotovoltaica")
    with b:
        numero("Capacidad de la planta (kWp)", "kwp", step=10.0, format="%.0f")
    c.text_input("Ubicación de la planta", key="ubicacion_planta")
    a, b = st.columns(2)
    a.text_input("Comercializador de la comunidad", key="comercializador_ce")
    b.text_input("Entrada en operación estimada", key="entrada_operacion", placeholder="DD/MM/AAAA")
    st.text_input("Quién hace la oferta (razón social y NIT de WE POWER o del vehículo)", key="oferente")

# ---------------- 5. Tarifa y precio ----------------
with t5:
    st.caption("El CU de cada cuenta va en la pestaña 3. El Cv es del comercializador: es el mismo para todas las cuentas.")
    a, b, c = st.columns(3)
    with a:
        numero("Cv, costo de comercialización ($/kWh)", "cv", step=1.0, format="%.2f")
    # PRECIO POR kWh: sale del descuento sobre el CU de cada cuenta. A futuro, este valor
    # lo puede ajustar el asesor en el CRM antes de enviar la oferta, pero solo entre el precio
    # mínimo y el máximo (PISO_PRECIO y AHORRO_MINIMO en calculos.py). Por fuera, no se genera la oferta.
    b.number_input("Descuento sobre el CU (%) — lo elige el asesor, igual para todas las cuentas",
                   min_value=0.0, max_value=99.0, step=0.5, key="descuento")
    with c:
        opcion("Cómo se paga", "forma_pago")
    numero("Generación mensual estimada de la planta (kWh/mes) — interno: para el PDE y el tope de 9,9 % por cuenta",
           "generacion_planta", step=1000.0, format="%.0f")

# ---------------- 6. Condiciones y contacto ----------------
hay_arriendo = any(st.session_state.get(k(i, "rel")) == "Arrendatario" for i in range(n))
with t6:
    st.text_input("Si un mes recibe menos energía de la asignada por causas de la comunidad (compensación)", key="compensacion",
                  placeholder="mecanismo de compensación por definir")
    a, b = st.columns(2)
    a.text_input("Requisito de estar al día", key="req_al_dia", placeholder="y estar al día con tu factura")
    b.text_input("Si tiene otro comercializador", key="cambio_comercializador", placeholder="te acompañamos en el cambio")
    a, b = st.columns(2)
    st.text_input("Quién paga el medidor si hay que cambiarlo (por definir)", key="costo_medidor",
                  placeholder="WE POWER, sin costo para ti / tú")
    a, b = st.columns(2)
    a.text_input("Fecha límite para que la planta arranque (si no, puede esperar hasta 3 meses o desistir)", key="fecha_limite_inicio",
                 placeholder="DD/MM/AAAA")
    b.text_input("Fecha estimada en que empieza a recibir energía", key="fecha_inicio", placeholder="DD/MM/AAAA")
    a, b = st.columns(2)
    a.text_input("Permanencia", key="permanencia", placeholder="Sin permanencia mínima / permanencia de __ meses")
    b.text_input("Cómo puede retirarse", key="retiro")
    if hay_arriendo:
        st.text_input("Qué pasa si el arriendo termina antes (por confirmar)", key="fin_arriendo_condicion")
    st.text_input("Enlace a la política de datos", key="enlace_datos")
    a, b = st.columns(2)
    a.text_input("WhatsApp para aceptar o rechazar", key="whatsapp")
    b.text_input("Correo para aceptar o rechazar", key="correo_ce")
    a, b, c, e = st.columns(4)
    a.text_input("Asesor", key="asesor")
    b.text_input("Cargo", key="cargo_asesor")
    c.text_input("Teléfono del asesor", key="tel_asesor")
    e.text_input("Correo del asesor", key="correo_asesor")

# =========================================================
# CÁLCULOS
# =========================================================

ss = st.session_state
contrib = {"Sí paga": True, "No paga": False}
cuentas_calc, cuentas_pdf = [], []
for i in range(n):
    consumos = [ss[k(i, f"c{m}")] for m in range(12)]
    residencial = ss[k(i, "tipo")] == "Residencial"
    cuentas_calc.append(Cuenta(
        consumos=consumos, meses=meses, cu=ss[k(i, "cu")] or 0,
        paga_contribucion=bool(contrib.get(ss[k(i, "contrib")])),
        estrato=ss[k(i, "estrato")] if residencial else None, niu=ss[k(i, "niu")],
    ))
    cuentas_pdf.append({
        "niu": ss[k(i, "niu")], "sic": ss[k(i, "sic")], "direccion": ss[k(i, "dir")],
        "tipo_usuario": ss[k(i, "tipo")], "estrato": ss[k(i, "estrato")] if residencial else None,
        "paga_contribucion": contrib.get(ss[k(i, "contrib")]), "medidor": ss[k(i, "medidor")],
        "relacion": ss[k(i, "rel")], "propietario": ss[k(i, "prop")], "fin_arriendo": ss[k(i, "fin")],
        "meses": meses, "consumos": consumos,
    })

entradas = Entradas(cuentas=cuentas_calc, cv=ss["cv"], descuento=(ss["descuento"] or 0) / 100,
                    generacion_planta=ss["generacion_planta"] or 0)
bloqueos, alertas, r = calcular(entradas)

st.divider()
st.subheader("Cálculos de la oferta")
sin_contrib = [i + 1 for i in range(n) if contrib.get(ss[k(i, "contrib")]) is None]
if sin_contrib:
    st.warning(f"Falta confirmar si paga contribución (cuenta {', '.join(map(str, sin_contrib))}). "
               "Mientras tanto se calcula como si **no** pagara.")
if bloqueos:
    for b_ in bloqueos:
        st.error(b_)
    st.caption("Mientras haya errores, las cifras salen en [corchetes] en el PDF.")
else:
    m = st.columns(3)
    m[0].metric("Energía asignada (kWh/mes)" + (" · total" if n > 1 else ""), num(r.energia_garantizada))
    m[1].metric("Precio por kWh (inicial)",
                pesos(r.precio_min, 2) if r.precio_unico else f"desde {pesos(r.precio_min, 2)}")
    m[2].metric("PDE" + (" de todas sus cuentas" if n > 1 else ""), porc(r.pde_total, 2) if r.pde_total else "—")
    m = st.columns(3)
    m[0].metric("Ahorro estimado al mes", pesos(r.ahorro_mes))
    m[1].metric("Ahorro estimado al año", pesos(r.ahorro_anio))
    if n == 1:
        rc = r.cuentas[0]
        m[2].metric("Ahorro por kWh", pesos(rc.ahorro_kwh, 2), f"{porc(rc.ahorro_pct_kwh)} de lo que paga hoy")
        st.caption(f"Precio permitido para esta cuenta: entre {pesos(rc.precio_minimo, 2)} y "
                   f"{pesos(rc.precio_maximo, 2)} por kWh.")
    if n > 1:
        st.dataframe(pd.DataFrame([{
            "Cuenta": x.etiqueta,
            "Mes más bajo": f"{x.mes_bajo_etiqueta} · {num(x.mes_bajo)}",
            "Energía asignada": num(x.energia_garantizada) + (" *" if x.con_tope else ""),
            "PDE": porc(x.pde, 2) if x.pde is not None else "—",
            "Precio/kWh": pesos(x.precio_ce, 2),
            "Precio permitido": f"{pesos(x.precio_minimo, 2)} a {pesos(x.precio_maximo, 2)}",
            "Ahorro/kWh": pesos(x.ahorro_kwh, 2),
            "Ahorro/mes": pesos(x.ahorro_mes),
            "Ahorro/año": pesos(x.ahorro_anio),
        } for x in r.cuentas]), hide_index=True)
        if any(x.con_tope for x in r.cuentas):
            st.caption(f"* Con tope de {porc(PDE_MAXIMO)} de la planta: se asigna menos del 80 %.")
    for a_ in alertas:
        st.warning(a_)
    if not alertas:
        st.success("Cumple todas las revisiones.")
    with st.expander("Ver el cálculo paso a paso"):
        for x in r.cuentas:
            if n > 1:
                st.markdown(f"**{x.etiqueta}**")
            cu = x.paga_hoy_kwh / (1 + x.contribucion)
            tope = (f" Topa en {porc(PDE_MAXIMO)} de la planta → **{num(x.energia_garantizada)} kWh/mes**."
                    if x.con_tope else "")
            st.markdown(f"""
1. **Mes más bajo:** {x.mes_bajo_etiqueta} con **{num(x.mes_bajo)} kWh**. Promedio: {num(x.promedio)} kWh/mes.
2. **Energía asignada:** {num(x.mes_bajo)} × {porc(COBERTURA, 0)} = **{num(x.energia_80)} kWh/mes**.{tope}
3. **Precio de la comunidad:** CU {pesos(cu, 2)} × (1 − {porc(entradas.descuento)}) − Cv {pesos(entradas.cv, 2)} = **{pesos(x.precio_ce, 2)}/kWh**. Permitido: mínimo {pesos(x.precio_minimo, 2)}; máximo {pesos(x.paga_hoy_kwh, 2)} × (1 − {porc(AHORRO_MINIMO, 0)}) − Cv {pesos(entradas.cv, 2)} = {pesos(x.precio_maximo, 2)}.
4. **Total por kWh de la comunidad:** {pesos(x.precio_ce, 2)} + Cv {pesos(entradas.cv, 2)} = **{pesos(x.total_kwh, 2)}**.
5. **Lo que paga hoy por kWh:** CU {pesos(cu, 2)} × (1 + contribución {porc(x.contribucion, 0)}) = **{pesos(x.paga_hoy_kwh, 2)}**.
6. **Ahorro por kWh:** {pesos(x.paga_hoy_kwh, 2)} − {pesos(x.total_kwh, 2)} = **{pesos(x.ahorro_kwh, 2)}** (= CU × (contribución + descuento)).
7. **Ahorro al mes:** {num(x.energia_garantizada)} kWh × {pesos(x.ahorro_kwh, 2)} = **{pesos(x.ahorro_mes)}**; al año × 12 = **{pesos(x.ahorro_anio)}**.
""" + (f"8. **PDE:** {num(x.energia_garantizada)} ÷ {num(entradas.generacion_planta)} = **{porc(x.pde, 2)}** (menor a 10 %)." if x.pde else ""))
        if n > 1:
            st.markdown(f"**Total del cliente:** energía {num(r.energia_garantizada)} kWh/mes · "
                        f"ahorro {pesos(r.ahorro_mes)}/mes · **{pesos(r.ahorro_anio)}/año** (suma de las cuentas).")

# =========================================================
# GENERAR EL PDF
# =========================================================

st.divider()
datos = {clave: ss[clave] for clave in TEXTOS}
datos.update({
    "emision": fecha(ss["emision"]), "dias": ss["dias"], "valida_hasta": fecha(valida),
    "valida_hasta_corta": fecha_corta(valida), "tipo_persona": ss["tipo_persona"], "tipo_doc": ss["tipo_doc"],
    "con_apoderado": ss["con_apoderado"], "forma_pago": ss["forma_pago"], "kwp": ss["kwp"], "cv": ss["cv"],
    "cuentas": cuentas_pdf,
})

# Si el precio de alguna cuenta está por fuera del mínimo o el máximo, no se deja generar la oferta.
precio_fuera = bloqueos_de_precio(entradas)
if precio_fuera:
    ss.pop("pdf", None)   # que no quede para descargar un PDF generado antes con otro precio
    st.error("No se puede generar la oferta: el precio por kWh está por fuera del rango permitido. "
             "Ajusta el descuento (el detalle está arriba, en los cálculos).")

# PENDIENTE (CRM): antes de generar la oferta en firme se necesita la aceptación (aprobación) de alguien
# con autorización. Por ahora la oferta se genera normal, sin esa aprobación; agregar ese paso al pasarla al CRM.
if st.button("Generar oferta en PDF", type="primary", disabled=bool(precio_fuera)):
    ss["pdf"] = generar_pdf(datos, None if bloqueos else r)

if ss.get("pdf"):
    nombre = f"Oferta_{(ss['numero'] or 'borrador').replace(' ', '_')}.pdf"
    st.success("Listo. Descarga la oferta:")
    st.download_button("⬇️ Descargar PDF", ss["pdf"], file_name=nombre, mime="application/pdf")
