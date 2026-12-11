"""
pdf_oferta.py — Dibuja la oferta en firme en PDF (tamaño carta) con ReportLab.

Diseño tomado del Figma "Design-WEWIN" (We Club): franja de 3 colores arriba, logo We Club,
portada oscura con degradado, páginas claras con tarjetas redondeadas, verde noche #052C16,
lima #DCE773 y letra Inter (la carpeta `fuentes/` tiene que subirse junto con este archivo;
si falta, el PDF sale igual con Helvetica).

No hace cuentas: recibe los datos que escribió el asesor (`d`) y los resultados de
calculos.py (`r`). Todo dato vacío sale como [corchete] en verde, para que se note qué falta.
"""

from __future__ import annotations

import os
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

from calculos import COBERTURA, Resultados
from formato import num, pesos, porc

# =========================================================
# MARCA Y TEXTOS FIJOS
# =========================================================

MARCA_WEB = "wepower.com.co"
MARCA_CORREO = "colombia@wepower.com.co"          # se usa si en la app no se escribe el correo de la comunidad
PIE_MARCA = "WE CLUB · Comunidades energéticas"

# Cobros que la comunidad NO hace. Salen fijos en $0 en la sección 5 (no se editan).
SIN_COSTO = [
    ("Cuota de administración de la comunidad", "no se cobra"),
    ("Aporte de ingreso", "no se cobra"),
    ("Obra o instalación en tu predio", "no se cobra: la planta está en otro lugar"),
]
MESES_ESPERA = 3   # si la planta se atrasa, el usuario puede esperar hasta estos meses o desistir sin costo

# =========================================================
# POLÍTICA COMERCIAL (decisiones de WE POWER). Se cambian aquí, no en la app.
# =========================================================
AVISO_RETIRO_MESES = 3     # el usuario se retira cuando quiera, avisando con esta anticipación (términos del ACE, cl. 8)
PERMANENCIA = f"puedes retirarte cuando quieras, avisándonos con {AVISO_RETIRO_MESES} meses de anticipación"
RETIRO = "Mientras se completa el trámite, sigues en la comunidad y pagas tu energía como siempre"
MEDIDOR = "lo cambiamos nosotros, sin costo para ti"
FIN_ARRIENDO = (f"puedes retirar esa cuenta de la comunidad, avisándonos con {AVISO_RETIRO_MESES} meses "
                "de anticipación")  # PENDIENTE: confirmar
CANAL_WHATSAPP = "301 982 9141"   # WhatsApp para aceptar o rechazar (número de Walter)
CANAL_CORREO = MARCA_CORREO  # colombia@wepower.com.co
OFERENTE = ""              # PENDIENTE: razón social y NIT de quien hace la oferta (WE POWER o el vehículo)
ENLACE_DATOS = ""          # PENDIENTE: enlace a la política de tratamiento de datos personales de WE POWER

# Si la comunidad todavía no está conformada (no hay planta, representante ni registro):
NOMBRE_SIN_CONFORMAR = "We Club"
TEXTO_EN_CONFORMACION = ("Estamos conformando tu comunidad energética. Cuando termine este proceso, "
                         "te compartiremos sus datos.")

# =========================================================
# COLORES (los del Figma)
# =========================================================

NOCHE = colors.HexColor("#052C16")      # verde noche: tarjetas oscuras, títulos
NEGRO = colors.HexColor("#0B0C10")
GRAFITO = colors.HexColor("#16181F")
TINTA = colors.HexColor("#16181F")      # texto principal
LIMA = colors.HexColor("#DCE773")       # acento
VERDE = colors.HexColor("#4CAE4F")
VERDE_OSC = colors.HexColor("#2E7D32")
SALVIA = colors.HexColor("#E8F0E6")     # fondo verde muy claro
GRIS = colors.HexColor("#F2F4F1")       # cajitas grises
LINEA = colors.HexColor("#E3E8E1")
BORDE = colors.HexColor("#E1E7E2")
TEXTO_2 = colors.HexColor("#4B5348")    # texto secundario en fondo claro
CLARO_1 = colors.HexColor("#E8F0E6")    # texto en fondo oscuro
CLARO_2 = colors.HexColor("#D5DDD3")
CLARO_3 = colors.HexColor("#B9C7BB")    # texto secundario en fondo oscuro
MENTA = colors.HexColor("#C2F8C4")      # [corchete] sobre fondo oscuro
BLANCO = colors.white

PAGE_W, PAGE_H = LETTER                 # 612 x 792 pt (el Figma es 816 x 1056 px = carta)
MARGIN = 42                             # 56 px del Figma
W = PAGE_W - 2 * MARGIN
ARRIBA = 78                             # donde empieza el contenido (debajo del encabezado)
ABAJO = 62                              # donde termina (encima del pie)
RADIO = 13                              # esquinas de las tarjetas (18 px)

# =========================================================
# LETRAS: Inter (texto) y ABeeZee (logo). Si no están, Helvetica.
# =========================================================

_DIR_FUENTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fuentes")


def _registrar_fuentes() -> bool:
    try:
        registradas = pdfmetrics.getRegisteredFontNames()
        for nombre in ("Inter-Regular", "Inter-Medium", "Inter-SemiBold", "Inter-Bold", "ABeeZee-Regular"):
            if nombre not in registradas:
                pdfmetrics.registerFont(TTFont(nombre, os.path.join(_DIR_FUENTES, nombre + ".ttf")))
        # <b> dentro de un párrafo: Regular -> SemiBold, SemiBold -> Bold
        for base, negrita in (("Inter-Regular", "Inter-SemiBold"), ("Inter-Medium", "Inter-SemiBold"),
                              ("Inter-SemiBold", "Inter-Bold"), ("Inter-Bold", "Inter-Bold")):
            pdfmetrics.registerFontFamily(base, normal=base, bold=negrita, italic=base, boldItalic=negrita)
        return True
    except Exception:
        return False


if _registrar_fuentes():
    FR, FM, FS, FB, FLOGO = "Inter-Regular", "Inter-Medium", "Inter-SemiBold", "Inter-Bold", "ABeeZee-Regular"
    MENOS = "−"
else:
    FR, FM, FS, FB, FLOGO = "Helvetica", "Helvetica", "Helvetica-Bold", "Helvetica-Bold", "Helvetica"
    MENOS = "-"


def estilo(nombre, **kw):
    base = dict(fontName=FR, fontSize=9.2, leading=13.6, textColor=TINTA)
    base.update(kw)
    return ParagraphStyle(nombre, **base)


S_BODY = estilo("body")
S_LISTA = estilo("lista", fontSize=8.9, leading=12.9)
S_MUTED = estilo("muted", fontSize=8.5, leading=12.6, textColor=TEXTO_2)
S_NOTE = estilo("note", fontSize=7.8, leading=11.4, textColor=TEXTO_2)
S_LABEL = estilo("label", fontName=FS, fontSize=7.6, leading=10, textColor=TEXTO_2)
S_VALUE = estilo("value", fontSize=9.2, leading=12.6)
S_CARD_T = estilo("cardt", fontName=FS, fontSize=12, leading=15, textColor=NOCHE)
S_H3 = estilo("h3", fontName=FS, fontSize=11.5, leading=14, textColor=NOCHE)
S_BOX_L = estilo("boxl", fontSize=8.4, leading=11.6, textColor=TEXTO_2)
S_BOX_V = estilo("boxv", fontName=FS, fontSize=15.5, leading=19, textColor=TINTA)
S_TH = estilo("th", fontName=FS, fontSize=6.8, leading=8.6, textColor=CLARO_2)
S_TD = estilo("td", fontSize=7.8, leading=10.2)
S_TDB = estilo("tdb", fontName=FS, fontSize=7.8, leading=10.2, textColor=NOCHE)
# fondo oscuro
S_D_BODY = estilo("dbody", fontSize=9.4, leading=14, textColor=CLARO_2)
S_D_LABEL = estilo("dlabel", fontName=FS, fontSize=8.6, leading=11, textColor=CLARO_3)
S_D_SMALL = estilo("dsmall", fontSize=8.2, leading=12, textColor=CLARO_3)


# =========================================================
# TEXTO: valor o [corchete]
# =========================================================

def ph(texto: str, oscuro: bool = False) -> str:
    """Marca de dato pendiente."""
    if oscuro:
        return f'<font color="#C2F8C4">[{escape(texto)}]</font>'
    return f'<font color="#2E7D32" backColor="#E6EFE3">[{escape(texto)}]</font>'


def v(valor, pendiente: str, oscuro: bool = False) -> str:
    """El valor escrito por el asesor o, si está vacío, el [corchete]."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return ph(pendiente, oscuro)
    return escape(str(valor))


def vn(valor, pendiente: str, formato=num, dec: int = 0, oscuro: bool = False) -> str:
    """Número con formato colombiano o [corchete]."""
    if valor is None:
        return ph(pendiente, oscuro)
    return escape(formato(valor, dec))


def plano(valor, pendiente: str, formato=None, dec: int = 0) -> str:
    """Igual que v/vn pero sin marcas (para textos dibujados directo en el lienzo)."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return f"[{pendiente}]"
    return formato(valor, dec) if formato else str(valor)


def P(texto: str, s: ParagraphStyle = S_BODY) -> Paragraph:
    return Paragraph(texto, s)


# =========================================================
# ÍCONOS (dibujados con líneas, como los del Figma)
# =========================================================

def icono(c, tipo, x, y, s, color, grosor=None):
    """Dibuja un ícono de lado s con la esquina inferior izquierda en (x, y)."""
    c.saveState()
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(grosor or max(0.9, s * 0.09))
    c.setLineCap(1)
    c.setLineJoin(1)

    def pt(a, b):
        return x + a * s, y + b * s

    def linea(*puntos):
        p = c.beginPath()
        p.moveTo(*pt(*puntos[0]))
        for q in puntos[1:]:
            p.lineTo(*pt(*q))
        c.drawPath(p, stroke=1, fill=0)

    if tipo == "check":
        linea((0.14, 0.52), (0.40, 0.26), (0.88, 0.76))
    elif tipo == "flecha":
        linea((0.12, 0.5), (0.86, 0.5))
        linea((0.58, 0.78), (0.88, 0.5), (0.58, 0.22))
    elif tipo == "persona":
        c.circle(*pt(0.5, 0.70), 0.17 * s, stroke=1, fill=0)
        c.arc(*pt(0.18, -0.06), *pt(0.82, 0.50), startAng=0, extent=180)
        linea((0.18, 0.22), (0.82, 0.22))
    elif tipo == "sol":
        c.circle(*pt(0.5, 0.5), 0.17 * s, stroke=1, fill=0)
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (0.71, 0.71), (-0.71, -0.71), (0.71, -0.71), (-0.71, 0.71)):
            linea((0.5 + dx * 0.29, 0.5 + dy * 0.29), (0.5 + dx * 0.42, 0.5 + dy * 0.42))
    elif tipo == "factura":
        c.roundRect(*pt(0.22, 0.10), 0.56 * s, 0.80 * s, 0.08 * s, stroke=1, fill=0)
        for yy in (0.66, 0.50, 0.34):
            linea((0.34, yy), (0.66 if yy != 0.34 else 0.52, yy))
    elif tipo == "baja":
        linea((0.10, 0.74), (0.38, 0.46), (0.56, 0.62), (0.88, 0.28))
        linea((0.62, 0.28), (0.88, 0.28), (0.88, 0.54))
    elif tipo == "rayo":
        p = c.beginPath()
        for i, q in enumerate(((0.58, 0.94), (0.24, 0.44), (0.47, 0.44), (0.40, 0.06), (0.76, 0.58), (0.52, 0.58))):
            (p.moveTo if i == 0 else p.lineTo)(*pt(*q))
        p.close()
        c.drawPath(p, stroke=0, fill=1)
    elif tipo == "punto":
        c.circle(*pt(0.5, 0.5), 0.16 * s, stroke=0, fill=1)
    c.restoreState()


def logo(c, x, y_centro, tam, oscuro):
    """Logo We Club: 'We' dentro de un rectángulo redondeado verde + 'Club'.
    tam = tamaño de letra (18 pt en las páginas, 26 en la portada)."""
    c.saveState()
    w_we = pdfmetrics.stringWidth("We", FLOGO, tam)
    pad = tam * 0.29
    alto = tam * 1.21
    ancho = w_we + 2 * pad
    c.setStrokeColor(VERDE)
    c.setLineWidth(max(1.0, tam * 0.062))
    c.roundRect(x, y_centro - alto / 2, ancho, alto, tam * 0.2, stroke=1, fill=0)
    base = y_centro - tam * 0.36
    c.setFont(FLOGO, tam)
    c.setFillColor(BLANCO if oscuro else VERDE)
    c.drawString(x + pad, base, "We")
    c.setFillColor(BLANCO if oscuro else NEGRO)
    c.drawString(x + ancho + tam * 0.25, base, "Club")
    c.restoreState()


# =========================================================
# PIEZAS (Flowables)
# =========================================================

class Caja(Flowable):
    """Tarjeta redondeada con contenido apilado (párrafos, tablas, otras piezas).
    Se puede partir entre páginas si es muy larga."""

    def __init__(self, contenido, fondo=BLANCO, alfa=1.0, borde=BORDE, borde_alfa=1.0, radio=RADIO,
                 pad=(14, 16, 14, 16), sep=0, centrar=False, grosor=0.8, guion=None, alto_min=0):
        super().__init__()
        self.contenido = [x for x in contenido if x is not None]
        self.fondo, self.alfa, self.borde, self.borde_alfa = fondo, alfa, borde, borde_alfa
        self.radio, self.pad, self.sep, self.centrar = radio, pad, sep, centrar
        self.grosor, self.guion, self.alto_min = grosor, guion, alto_min

    def _copia(self, contenido):
        return Caja(contenido, self.fondo, self.alfa, self.borde, self.borde_alfa, self.radio, self.pad,
                    self.sep, self.centrar, self.grosor, self.guion)

    def _medir(self, aw):
        iw = aw - self.pad[1] - self.pad[3]
        self._hs = [f.wrap(iw, 10 ** 6)[1] for f in self.contenido]
        return sum(self._hs) + self.sep * max(0, len(self._hs) - 1)

    def wrap(self, aw, ah):
        self.width = aw
        self._alto_contenido = self._medir(aw)
        self.height = max(self.alto_min, self._alto_contenido + self.pad[0] + self.pad[2])
        return self.width, self.height

    def split(self, aw, ah):
        self.wrap(aw, ah)
        if self.height <= ah:
            return [self]
        iw = aw - self.pad[1] - self.pad[3]
        libre = ah - self.pad[0] - self.pad[2]
        primeros, resto, usado = [], list(self.contenido), 0
        while resto:
            f = resto[0]
            extra = self.sep if primeros else 0
            h = f.wrap(iw, 10 ** 6)[1]
            if usado + extra + h <= libre:
                primeros.append(resto.pop(0))
                usado += extra + h
                continue
            queda = libre - usado - extra
            partes = f.split(iw, queda) if queda > 24 else []
            if len(partes) >= 2:
                primeros.append(partes[0])
                resto = list(partes[1:]) + resto[1:]
            break
        if not primeros:
            return []
        return [self._copia(primeros)] + ([self._copia(resto)] if resto else [])

    def draw(self):
        c = self.canv
        c.saveState()
        if self.fondo is not None:
            c.setFillColor(self.fondo)
            c.setFillAlpha(self.alfa)
        if self.borde is not None:
            c.setStrokeColor(self.borde)
            c.setStrokeAlpha(self.borde_alfa)
            c.setLineWidth(self.grosor)
            if self.guion:
                c.setDash(*self.guion)
        if self.fondo is not None or self.borde is not None:
            c.roundRect(0, 0, self.width, self.height, self.radio,
                        stroke=1 if self.borde is not None else 0, fill=1 if self.fondo is not None else 0)
        c.restoreState()
        y = self.height - self.pad[0]
        if self.centrar:
            y = self.height - (self.height - self._alto_contenido) / 2
        for f, h in zip(self.contenido, self._hs):
            y -= h
            f.drawOn(c, self.pad[3], y)
            y -= self.sep


def pila(contenido, sep=0):
    """Contenido apilado sin fondo ni borde (para columnas)."""
    return Caja(contenido, fondo=None, borde=None, pad=(0, 0, 0, 0), sep=sep)


class Fila(Flowable):
    """Pone piezas una al lado de la otra; las Caja se estiran a la misma altura.
    anchos: lista con el ancho en pt de cada pieza, o None para repartir el resto."""

    def __init__(self, items, anchos=None, sep=9):
        super().__init__()
        self.items, self.anchos, self.sep = items, anchos, sep

    def _ws(self, aw):
        an = self.anchos or [None] * len(self.items)
        fijo = sum(a for a in an if a)
        libres = sum(1 for a in an if not a)
        resto = (aw - fijo - self.sep * (len(self.items) - 1)) / libres if libres else 0
        return [a or resto for a in an]

    def wrap(self, aw, ah):
        self.width = aw
        self._w = self._ws(aw)
        for it in self.items:
            if isinstance(it, Caja) and it.fondo is not None:
                it.alto_min = 0
        hs = [it.wrap(w, ah)[1] for it, w in zip(self.items, self._w)]
        self.height = max(hs)
        for it, w in zip(self.items, self._w):
            if isinstance(it, Caja) and (it.fondo is not None or it.borde is not None):
                it.alto_min = self.height
        self._hs = [it.wrap(w, ah)[1] for it, w in zip(self.items, self._w)]
        return aw, self.height

    def draw(self):
        x = 0
        for it, w, h in zip(self.items, self._w, self._hs):
            alto_fijo = isinstance(it, Caja) and it.fondo is None and it.borde is None
            y = self.height - h if alto_fijo else (self.height - h) / 2
            it.drawOn(self.canv, x, y)
            x += w + self.sep


class Signo(Flowable):
    """Un − + × = entre cajitas."""

    def __init__(self, texto, ancho=16, tam=18, color=TEXTO_2):
        super().__init__()
        self.texto, self.ancho, self.tam, self.color = texto, ancho, tam, color

    def wrap(self, aw, ah):
        self.width, self.height = self.ancho, self.tam
        return self.width, self.height

    def draw(self):
        self.canv.setFillColor(self.color)
        self.canv.setFont(FR, self.tam)
        self.canv.drawCentredString(self.ancho / 2, self.tam * 0.18, self.texto)


class Chip(Flowable):
    """Pastilla redondeada del ancho de su texto."""

    def __init__(self, texto, fondo=LIMA, alfa=1.0, color=NOCHE, fuente=None, tam=8.5, pad_x=9, alto=None,
                 espacio=0.0, icono_tipo=None):
        super().__init__()
        self.texto, self.fondo, self.alfa, self.color = texto, fondo, alfa, color
        self.fuente, self.tam, self.pad_x = fuente or FS, tam, pad_x
        self.alto = alto or tam * 2.3
        self.espacio, self.icono_tipo = espacio, icono_tipo

    def wrap(self, aw, ah):
        ancho_txt = pdfmetrics.stringWidth(self.texto, self.fuente, self.tam) + self.espacio * len(self.texto)
        extra = self.tam * 1.5 if self.icono_tipo else 0
        self.width = min(aw, ancho_txt + 2 * self.pad_x + extra)
        self.height = self.alto
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.saveState()
        c.setFillColor(self.fondo)
        c.setFillAlpha(self.alfa)
        c.roundRect(0, 0, self.width, self.height, self.height / 2, stroke=0, fill=1)
        c.restoreState()
        x = self.pad_x
        if self.icono_tipo:
            icono(c, self.icono_tipo, x - 1, self.height / 2 - self.tam * 0.55, self.tam * 1.1, self.color)
            x += self.tam * 1.5
        c.setFillColor(self.color)
        c.setFont(self.fuente, self.tam)
        c.drawString(x, self.height / 2 - self.tam * 0.36, self.texto, charSpace=self.espacio)


class Icono(Flowable):
    """Ícono dentro de un círculo o cuadrito redondeado."""

    def __init__(self, tipo, tam=26, fondo=SALVIA, color=NOCHE, redondo=False):
        super().__init__()
        self.tipo, self.tam, self.fondo, self.color, self.redondo = tipo, tam, fondo, color, redondo

    def wrap(self, aw, ah):
        self.width = self.height = self.tam
        return self.tam, self.tam

    def draw(self):
        c, s = self.canv, self.tam
        c.setFillColor(self.fondo)
        if self.redondo:
            c.circle(s / 2, s / 2, s / 2, stroke=0, fill=1)
        else:
            c.roundRect(0, 0, s, s, s * 0.28, stroke=0, fill=1)
        icono(c, self.tipo, s * 0.24, s * 0.24, s * 0.52, self.color)


class Lista(Flowable):
    """Viñetas con ícono (chulito, flecha o punto). Se parte entre páginas por renglón."""

    def __init__(self, items, tipo="check", color=VERDE, s=S_BODY, sep=6, sangria=18, tam=9.5):
        super().__init__()
        self.items = [P(t, s) if isinstance(t, str) else t for t in items]
        self.tipo, self.color, self.s, self.sep, self.sangria, self.tam = tipo, color, s, sep, sangria, tam

    def _copia(self, items):
        return Lista(items, self.tipo, self.color, self.s, self.sep, self.sangria, self.tam)

    def wrap(self, aw, ah):
        self.width = aw
        self._hs = [p.wrap(aw - self.sangria, ah)[1] for p in self.items]
        self.height = sum(self._hs) + self.sep * max(0, len(self._hs) - 1)
        return aw, self.height

    def split(self, aw, ah):
        self.wrap(aw, ah)
        usado, k = 0, 0
        for h in self._hs:
            if usado + h > ah:
                break
            usado += h + self.sep
            k += 1
        if k == 0:
            return []
        if k == len(self.items):
            return [self]
        return [self._copia(self.items[:k]), self._copia(self.items[k:])]

    def draw(self):
        c = self.canv
        y = self.height
        for p, h in zip(self.items, self._hs):
            centro = y - self.s.leading * 0.5 - 0.5
            icono(c, self.tipo, 0, centro - self.tam / 2, self.tam, self.color, grosor=1.3)
            y -= h
            p.drawOn(c, self.sangria, y)
            y -= self.sep


class Campos(Flowable):
    """Cuadrícula de 2 columnas: rayita arriba, etiqueta y valor (como 'Los datos de su empresa')."""

    def __init__(self, pares, columnas=2, sep_col=16, sep_fila=7, oscuro=False):
        super().__init__()
        e_l = S_D_LABEL if oscuro else S_LABEL
        e_v = estilo("dv", fontSize=9.2, leading=12.6, textColor=BLANCO) if oscuro else S_VALUE
        self.celdas = [(P(k, e_l), P(val, e_v)) for k, val in pares]
        self.columnas, self.sep_col, self.sep_fila, self.oscuro = columnas, sep_col, sep_fila, oscuro

    def wrap(self, aw, ah):
        self.width = aw
        self._cw = (aw - self.sep_col * (self.columnas - 1)) / self.columnas
        self._filas = []
        for i in range(0, len(self.celdas), self.columnas):
            fila = self.celdas[i:i + self.columnas]
            alto = max(k.wrap(self._cw, ah)[1] + 1.5 + val.wrap(self._cw, ah)[1] for k, val in fila) + 6
            self._filas.append((fila, alto))
        self.height = sum(a for _, a in self._filas) + self.sep_fila * max(0, len(self._filas) - 1)
        return aw, self.height

    def draw(self):
        c = self.canv
        y = self.height
        for fila, alto in self._filas:
            for j, (k, val) in enumerate(fila):
                x = j * (self._cw + self.sep_col)
                c.setStrokeColor(colors.Color(1, 1, 1, 0.16) if self.oscuro else LINEA)
                c.setLineWidth(0.8)
                c.line(x, y, x + self._cw, y)
                hk = k.wrap(self._cw, 1000)[1]
                hv = val.wrap(self._cw, 1000)[1]
                k.drawOn(c, x, y - 6 - hk)
                val.drawOn(c, x, y - 6 - hk - 1.5 - hv)
            y -= alto + self.sep_fila


class Renglones(Flowable):
    """Etiqueta a la izquierda, valor a la derecha, rayita entre renglones (tarjeta del asesor)."""

    def __init__(self, pares, oscuro=False, tam=9):
        super().__init__()
        c_k = CLARO_3 if oscuro else TEXTO_2
        c_v = LIMA if oscuro else NOCHE
        self.pares = [(P(k, estilo("rk", fontSize=tam, leading=tam * 1.35, textColor=c_k)),
                       P(val, estilo("rv", fontName=FS, fontSize=tam, leading=tam * 1.35, textColor=c_v,
                                     alignment=TA_RIGHT)))
                      for k, val in pares]
        self.oscuro, self.alto_fila = oscuro, tam * 2.6

    def wrap(self, aw, ah):
        self.width = aw
        self._alturas = []
        for k, val in self.pares:
            hk = k.wrap(aw * 0.36, ah)[1]
            hv = val.wrap(aw * 0.62, ah)[1]
            self._alturas.append(max(self.alto_fila, max(hk, hv) + 10))
        self.height = sum(self._alturas)
        return aw, self.height

    def draw(self):
        c = self.canv
        y = self.height
        for i, ((k, val), alto) in enumerate(zip(self.pares, self._alturas)):
            hk = k.wrap(self.width * 0.36, 1000)[1]
            hv = val.wrap(self.width * 0.62, 1000)[1]
            k.drawOn(c, 0, y - alto / 2 - hk / 2)
            val.drawOn(c, self.width * 0.38, y - alto / 2 - hv / 2)
            y -= alto
            if i < len(self.pares) - 1:
                c.setStrokeColor(colors.Color(1, 1, 1, 0.14) if self.oscuro else LINEA)
                c.setLineWidth(0.8)
                c.line(0, y, self.width, y)


class Titulo(Flowable):
    """Rótulo pequeño ('SECCIÓN 01') y título grande, como 'SIGUIENTE PASO' del Figma."""

    def __init__(self, numero, texto, oscuro=False, rotulo=None):
        super().__init__()
        self.numero, self.texto, self.oscuro = numero, texto, oscuro
        self.rotulo = rotulo or f"SECCIÓN {numero:02d}"

    def wrap(self, aw, ah):
        self.width, self.height = aw, 36
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(LIMA if self.oscuro else VERDE_OSC)
        c.setFont(FB, 7.4)
        c.drawString(0, self.height - 7.5, self.rotulo, charSpace=1.3)
        c.setFillColor(BLANCO if self.oscuro else NOCHE)
        c.setFont(FS, 19.5)
        c.drawString(0, 4, self.texto, charSpace=-0.35)


class Meses(Flowable):
    """Los 12 meses en cuadritos; el mes más bajo en lima."""

    def __init__(self, etiquetas, valores, i_bajo):
        super().__init__()
        self.etiquetas, self.valores, self.i_bajo = etiquetas, valores, i_bajo

    def wrap(self, aw, ah):
        self.width, self.height = aw, 2 * 41 + 7
        return self.width, self.height

    def draw(self):
        c = self.canv
        gap = 7
        cw = (self.width - 5 * gap) / 6
        for i in range(12):
            fila, col = divmod(i, 6)
            x = col * (cw + gap)
            y = self.height - (fila + 1) * 41 - fila * gap
            bajo = i == self.i_bajo
            c.setFillColor(LIMA if bajo else GRIS)
            c.roundRect(x, y, cw, 41, 9, stroke=0, fill=1)
            etq, falta_e = self.etiquetas[i]
            val, falta_v = self.valores[i]
            c.setFont(FR, 7.4)
            c.setFillColor(VERDE_OSC if falta_e else (NOCHE if bajo else TEXTO_2))
            c.drawCentredString(x + cw / 2, y + 27, etq)
            c.setFont(FS, 10.5)
            c.setFillColor(VERDE_OSC if falta_v else (NOCHE if bajo else TINTA))
            c.drawCentredString(x + cw / 2, y + 12.5, val)
            if bajo:
                c.setFont(FB, 5.4)
                c.drawCentredString(x + cw / 2, y + 4.5, "MES MÁS BAJO", charSpace=0.6)


class Barra(Flowable):
    """Rayita de color (la de 44 px debajo de 'WE CLUB' en la portada)."""

    def __init__(self, ancho=33, alto=2.4, color=LIMA):
        super().__init__()
        self.ancho, self.alto, self.color = ancho, alto, color

    def wrap(self, aw, ah):
        self.width, self.height = self.ancho, self.alto
        return self.width, self.height

    def draw(self):
        self.canv.setFillColor(self.color)
        self.canv.roundRect(0, 0, self.ancho, self.alto, self.alto / 2, stroke=0, fill=1)


def tabla(filas, anchos, total=False):
    """Tabla con encabezado verde noche; la última fila resaltada si es de totales."""
    t = Table(filas, colWidths=anchos, repeatRows=1)
    est = [
        ("BACKGROUND", (0, 0), (-1, 0), NOCHE),
        ("BACKGROUND", (0, 1), (-1, -1), BLANCO),
        ("BOX", (0, 0), (-1, -1), 0.8, BORDE),
        ("LINEBELOW", (0, 1), (-1, -2), 0.6, LINEA),
        ("ROUNDEDCORNERS", [10, 10, 10, 10]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
    ]
    if total:
        est.append(("BACKGROUND", (0, -1), (-1, -1), SALVIA))
    t.setStyle(TableStyle(est))
    return t


# =========================================================
# FONDOS, ENCABEZADO Y PIE
# =========================================================

def _franja(c):
    """Franja de 3 colores arriba: 70 % verde noche, 20 % verde, 10 % lima."""
    for x0, x1, color in ((0, 0.7, NOCHE), (0.7, 0.9, VERDE), (0.9, 1.0, LIMA)):
        c.setFillColor(color)
        c.rect(PAGE_W * x0, PAGE_H - 4.5, PAGE_W * (x1 - x0) + 0.5, 4.5, stroke=0, fill=1)


def _brillo(c, cx, cy, radio, intensidad=0.30, pasos=40):
    """Resplandor verde difuso (círculos superpuestos casi transparentes)."""
    a = 1 - (1 - intensidad) ** (1 / pasos)
    c.saveState()
    c.setFillColor(VERDE)
    c.setFillAlpha(a)
    for i in range(pasos, 0, -1):
        c.circle(cx, cy, radio * i / pasos, stroke=0, fill=1)
    c.restoreState()


def _encabezado(c, oscuro, correo, extra, tam_logo=18):
    logo(c, MARGIN, PAGE_H - 30.5, tam_logo, oscuro)
    c.setFont(FS, 8.3)
    c.setFillColor(BLANCO if oscuro else NOCHE)
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 27, MARCA_WEB)
    c.setFont(FR, 8.3)
    c.setFillColor(CLARO_3 if oscuro else NOCHE)
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 39.5, correo + (f" · {extra}" if extra else ""))
    c.saveState()
    if oscuro:
        c.setStrokeColor(BLANCO)
        c.setStrokeAlpha(0.16)
    else:
        c.setStrokeColor(colors.HexColor("#DCE1DE"))
    c.setLineWidth(0.75)
    c.line(MARGIN, PAGE_H - 52.5, PAGE_W - MARGIN, PAGE_H - 52.5)
    c.restoreState()


def _fondo_oscuro(c, brillo_arriba=True):
    c.linearGradient(0, PAGE_H, PAGE_W, 0, (NEGRO, GRAFITO, NOCHE), positions=(0, 0.4, 1), extend=True)
    if brillo_arriba:
        _brillo(c, PAGE_W * 0.80, PAGE_H - 105, 185)
    else:
        _brillo(c, PAGE_W * 0.92, 60, 230, intensidad=0.26)


def _fondo_claro(c):
    c.linearGradient(0, PAGE_H, 0, 0, (SALVIA, BLANCO), extend=True)


def lienzo_con_pie(texto_der):
    """Canvas que al final pone el pie de cada página: 'WE CLUB · ...' y 'Página X de Y'."""

    class Lienzo(rl_canvas.Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._paginas = []
            self._oscura = False

        def showPage(self):
            self._paginas.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._paginas)
            for estado in self._paginas:
                self.__dict__.update(estado)
                oscura = estado.get("_oscura", False)
                self.saveState()
                if oscura:
                    self.setStrokeColor(BLANCO)
                    self.setStrokeAlpha(0.16)
                else:
                    self.setStrokeColor(colors.HexColor("#DCE1DE"))
                self.setLineWidth(0.75)
                self.line(MARGIN, 46, PAGE_W - MARGIN, 46)
                self.restoreState()
                self.setFont(FR, 8.2)
                self.setFillColor(CLARO_3 if oscura else TEXTO_2)
                self.drawString(MARGIN, 27, PIE_MARCA)
                self.drawRightString(PAGE_W - MARGIN, 27, f"{texto_der} · Página {self._pageNumber} de {total}")
                super().showPage()
            super().save()

    return Lienzo


# =========================================================
# PORTADA (página oscura, como "02 · Presentación" del Figma)
# =========================================================

class Portada(Flowable):
    """Ocupa toda la primera página: saludo, cifras clave, recuadro lima, y abajo la tarjeta
    de la oferta y la del asesor."""

    def __init__(self, d, r, n):
        super().__init__()
        self.d, self.r, self.n = d, r, n

    def wrap(self, aw, ah):
        self.width, self.height = aw, ah - 1
        return self.width, self.height

    def _bloques(self, tam_saludo, tam_intro):
        d, r, n = self.d, self.r, self.n
        varias = n > 1
        empresa = d.get("tipo_persona") == "Empresa"
        nombre = v(d.get("cliente"), "Razón social" if empresa else "Nombre del cliente", oscuro=True)
        if d.get("cliente"):
            nombre = f'<font color="#DCE773">{nombre}</font>'
        saludo = P(f"¡Hola, {nombre}!", estilo("sal", fontName=FS, fontSize=tam_saludo,
                                                leading=tam_saludo * 1.1, textColor=BLANCO))
        comunidad = v(d.get("comunidad"), "Nombre de la comunidad", oscuro=True)
        objeto = f"tus {n} cuentas reciban" if varias else "tu cuenta reciba"
        intro = P(f"Con tu consumo de los últimos 12 meses preparamos esta oferta para que {objeto} energía "
                  f'solar de la <font color="#FFFFFF"><b>Comunidad Energética {comunidad}</b></font> y pagues '
                  f"menos por tu energía. Aquí está todo lo que necesitas para decidir.",
                  estilo("intro", fontSize=tam_intro, leading=tam_intro * 1.5, textColor=CLARO_1))
        intro2 = P('<font color="#FFFFFF"><b>No tienes que hacer obras ni instalar paneles.</b></font> La planta '
                   "solar de la comunidad está en otro lugar y entrega su energía a la red; a ti te corresponde tu "
                   "parte cada mes, a un precio menor que el que pagas hoy por kWh.",
                   estilo("intro2", fontSize=tam_intro * 0.82, leading=tam_intro * 0.82 * 1.55, textColor=CLARO_2))
        return saludo, intro, intro2

    def _cifras(self):
        d, r, n = self.d, self.r, self.n
        varias = n > 1
        if r is None:
            precio, sub_precio = ph("$___", True), "por kWh · valor inicial"
        elif r.precio_unico:
            precio, sub_precio = escape(pesos(r.precio_min, 2)), "por kWh · valor inicial"
        else:
            precio, sub_precio = escape(pesos(r.precio_min, 2)), "desde, por kWh · cambia según la cuenta"
        s_v = estilo("kv", fontName=FS, fontSize=19, leading=23, textColor=LIMA, alignment=TA_CENTER)
        s_s = estilo("ks", fontSize=8.4, leading=11.2, textColor=CLARO_3, alignment=TA_CENTER)
        tiles = [
            (vn(r and r.energia_garantizada, "___", oscuro=True) + " kWh",
             f"al mes, sumando tus {n} cuentas" if varias else "al mes: el 80 % de tu mes de menor consumo"),
            (precio, sub_precio),
            (vn(r and r.ahorro_anio, "$___", pesos, oscuro=True),
             "ahorro estimado al año" + (", todas tus cuentas" if varias else "")),
        ]
        return Fila([Caja([P(a, s_v), Spacer(1, 3), P(b, s_s)], fondo=LIMA, alfa=0.10, borde=None,
                          pad=(13, 10, 13, 10), centrar=True) for a, b in tiles], sep=9)

    def _llamado(self):
        d = self.d
        responde = v(d.get("valida_hasta_corta"), "DD/MM")
        return Caja([
            P("En las páginas siguientes encontrarás la energía que te asignamos, tu ahorro estimado "
              "—calculado con tu propio consumo y la tarifa que pagas hoy— y cómo aceptar.",
              estilo("ll", fontName=FS, fontSize=12.6, leading=18, textColor=NOCHE)),
            Spacer(1, 5),
            P(f"Responde antes del <b>{responde}</b> por WhatsApp o correo. La energía asignada se explica en la "
              "sección 4 y el ahorro, que es una estimación, en la sección 5.",
              estilo("ll2", fontSize=9, leading=13, textColor=NOCHE)),
        ], fondo=LIMA, borde=None, pad=(16, 20, 16, 20))

    def _abajo(self):
        d = self.d
        oferta = Caja([
            P("OFERTA EN FIRME · AUTOGENERACIÓN COLECTIVA", estilo("of1", fontName=FB, fontSize=8, leading=10,
                                                                   textColor=BLANCO)),
            Spacer(1, 5),
            P("Comunidad Energética", estilo("of2", fontName=FB, fontSize=11, leading=13, textColor=LIMA)),
            P(v(d.get("comunidad"), "Nombre de la comunidad", True),
              estilo("of3", fontName=FB, fontSize=19, leading=22, textColor=LIMA)),
            Spacer(1, 7), Barra(), Spacer(1, 9),
            P(f'Oferta N.º <b>{v(d.get("numero"), "0000", True)}</b> · emitida el '
              f'{v(d.get("emision"), "DD/MM/AAAA", True)}', S_D_BODY),
            P(f'Válida hasta el <b>{v(d.get("valida_hasta"), "DD/MM/AAAA", True)}</b>'
              + (f' ({escape(str(d.get("dias")))} días)' if d.get("dias") else ""), S_D_BODY),
        ], fondo=BLANCO, alfa=0.05, borde=BLANCO, borde_alfa=0.12, pad=(16, 18, 16, 18))
        cabeza = Fila([Icono("persona", 34, fondo=NOCHE, color=LIMA, redondo=True),
                       pila([P("Tu asesor", estilo("a0", fontSize=8, leading=10, textColor=TEXTO_2)),
                             P(v(d.get("asesor"), "Nombre del asesor"),
                               estilo("a1", fontName=FS, fontSize=13, leading=16, textColor=NOCHE))])],
                      anchos=[34, None], sep=10)
        asesor = Caja([
            cabeza, Spacer(1, 11),
            P(v(d.get("cargo_asesor"), "Cargo"), estilo("a2", fontSize=9, leading=13, textColor=TEXTO_2)),
            P(v(d.get("tel_asesor"), "Teléfono"), estilo("a3", fontSize=10.5, leading=16, textColor=TINTA)),
            P(v(d.get("correo_asesor"), "Correo electrónico"),
              estilo("a4", fontSize=10.5, leading=16, textColor=TINTA)),
        ], fondo=BLANCO, borde=None, pad=(16, 18, 16, 18))
        return Fila([oferta, asesor], sep=9)

    def draw(self):
        c = self.canv
        d = self.d
        aw, ah = self.width, self.height
        abajo = self._abajo()
        h_abajo = abajo.wrap(aw, ah)[1]
        cifras = self._cifras()
        h_cifras = cifras.wrap(aw, ah)[1]
        llamado = self._llamado()
        h_llamado = llamado.wrap(aw, ah)[1]

        # El saludo y la introducción se achican si el nombre es muy largo.
        for tam_saludo, tam_intro in ((42, 13.4), (36, 13), (31, 12.4), (27, 11.8), (23, 11.2)):
            saludo, intro, intro2 = self._bloques(tam_saludo, tam_intro)
            hs = [saludo.wrap(aw, ah)[1], intro.wrap(aw - 10, ah)[1], intro2.wrap(aw - 10, ah)[1]]
            arriba = 22 + 16 + hs[0] + 14 + hs[1] + 10 + hs[2]
            if arriba + 22 + h_cifras + 12 + h_llamado + 16 + h_abajo <= ah:
                break

        y = ah
        # pastilla "OFERTA EN FIRME · N.º 0000"
        pastilla = Chip(f'OFERTA EN FIRME · N.º {plano(d.get("numero"), "0000")}', fondo=LIMA, alfa=0.13,
                        color=LIMA, fuente=FB, tam=7.4, alto=19, espacio=1.1, pad_x=11)
        pastilla.wrap(aw, ah)
        y -= 19
        pastilla.drawOn(c, 0, y)
        y -= 16 + hs[0]
        saludo.drawOn(c, 0, y)
        y -= 14 + hs[1]
        intro.drawOn(c, 0, y)
        y -= 10 + hs[2]
        intro2.drawOn(c, 0, y)

        # cifras y recuadro lima: centrados en el espacio libre entre la intro y las tarjetas de abajo
        libre = y - h_abajo
        bloque = h_cifras + 12 + h_llamado
        y = h_abajo + (libre + bloque) / 2
        y -= h_cifras
        cifras.drawOn(c, 0, y)
        y -= 12 + h_llamado
        llamado.drawOn(c, 0, y)
        abajo.drawOn(c, 0, 0)


# =========================================================
# LA OFERTA
# =========================================================

def _tipo_txt(c):
    t = c.get("tipo_usuario") or ""
    if t == "Residencial" and c.get("estrato"):
        t = f"Residencial estrato {c['estrato']}"
    return t


def _contrib_txt(c, largo=True):
    p = c.get("paga_contribucion")
    if p is None:
        return None
    if largo:
        return "Sí, 20 % · según tu factura" if p else "No · según tu factura"
    return "Sí (20 %)" if p else "No"


def _predio_txt(c):
    if c.get("relacion") == "Arrendatario":
        return (f'Arrendado · propietario: {v(c.get("propietario"), "Nombre")} · '
                f'hasta {v(c.get("fin_arriendo"), "DD/MM/AAAA")}')
    return "Propio"


def _caja_calculo(etiqueta, valor, nota=None, tipo="gris"):
    """Cajita de 'Cómo se calcula'. tipo: gris, salvia, borde (resultado) u oscura."""
    oscura = tipo == "oscura"
    s_l = estilo("cl", fontSize=8.2, leading=11.2, textColor=CLARO_3 if oscura else TEXTO_2)
    s_v = estilo("cv", fontName=FS, fontSize=16, leading=20,
                 textColor=LIMA if oscura else (VERDE_OSC if tipo == "borde" else (NOCHE if tipo == "salvia" else TINTA)))
    contenido = [P(etiqueta, s_l), Spacer(1, 4), P(valor, s_v)]
    if nota:
        contenido += [Spacer(1, 2), P(nota, estilo("cn", fontSize=7.8, leading=10.5,
                                                    textColor=CLARO_2 if oscura else TEXTO_2))]
    fondo = {"gris": GRIS, "salvia": SALVIA, "borde": BLANCO, "oscura": NOCHE}[tipo]
    borde = VERDE if tipo == "borde" else None
    return Caja(contenido, fondo=fondo, borde=borde, radio=10, pad=(10, 11, 10, 11), grosor=1)


def generar_pdf(d: dict, r: Resultados | None) -> bytes:
    """d: datos escritos en la app (textos, fechas ya formateadas, cuentas).
    r: resultados de calculos.calcular (None si aún faltan datos).

    La oferta cambia según: persona natural o empresa; una cuenta o varias;
    y si cada cuenta es propia o arrendada."""
    buf = BytesIO()
    d = dict(d)
    conformada = d.get("comunidad_conformada", True)
    if not conformada and not (d.get("comunidad") or "").strip():
        d["comunidad"] = NOMBRE_SIN_CONFORMAR
    # Datos fijos de la empresa: si en la app quedan vacíos, se usan los de arriba.
    for clave, por_defecto in (("whatsapp", CANAL_WHATSAPP), ("correo_ce", CANAL_CORREO),
                               ("oferente", OFERENTE), ("enlace_datos", ENLACE_DATOS)):
        if not (d.get(clave) or "").strip():
            d[clave] = por_defecto
    cuentas = d.get("cuentas") or [{}]
    n = len(cuentas)
    varias = n > 1
    empresa = d.get("tipo_persona") == "Empresa"
    arrendadas = [c for c in cuentas if c.get("relacion") == "Arrendatario"]
    rcs = r.cuentas if r else [None] * n

    correo_marca = (d.get("correo_ce") or "").strip() or MARCA_CORREO
    whatsapp = (d.get("whatsapp") or "").strip()

    def pagina_oscura(brillo_arriba):
        def dibujar(c, _doc):
            c._oscura = True
            _fondo_oscuro(c, brillo_arriba)
            _franja(c)
            _encabezado(c, True, correo_marca, whatsapp, tam_logo=23 if brillo_arriba else 18)
        return dibujar

    def pagina_clara(c, _doc):
        c._oscura = False
        _fondo_claro(c)
        _franja(c)
        _encabezado(c, False, correo_marca, whatsapp)

    def marco(nombre):
        return Frame(MARGIN, ABAJO, W, PAGE_H - ARRIBA - ABAJO, id=nombre,
                     leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    numero = d.get("numero") or "[0000]"
    doc = BaseDocTemplate(buf, pagesize=LETTER, leftMargin=MARGIN, rightMargin=MARGIN,
                          topMargin=ARRIBA, bottomMargin=ABAJO,
                          title=f"Oferta en firme N.º {numero}",
                          author=d.get("oferente") or "WE POWER · We Club")
    doc.addPageTemplates([
        PageTemplate("portada", [marco("p")], onPage=pagina_oscura(True), autoNextPageTemplate="clara"),
        PageTemplate("clara", [marco("c")], onPage=pagina_clara),
        PageTemplate("oscura", [marco("o")], onPage=pagina_oscura(False)),
    ])
    s = []

    def salto(alto):
        # Con una cuenta, cada página empieza fija. Con varias, las tablas crecen: solo se
        # salta de página si no queda espacio, para no dejar páginas casi vacías.
        return CondPageBreak(alto) if varias else PageBreak()

    cliente = v(d.get("cliente"), "Razón social" if empresa else "Nombre del cliente")
    comunidad = v(d.get("comunidad"), "Nombre de la comunidad")
    responde = d.get("valida_hasta_corta")
    ESPACIO = 18

    # ================= PÁGINA 1: PORTADA =================
    s.append(Portada(d, r, n))
    s.append(NextPageTemplate("clara"))
    s.append(PageBreak())

    # ================= 1. Tus datos =================
    if empresa:
        persona = [
            ("Razón social", cliente),
            ("NIT", v(d.get("num_doc"), "NIT")),
            ("Representante legal", f'{v(d.get("rep_nombre"), "Nombre")} · CC {v(d.get("rep_doc"), "Número")}'),
        ]
        if d.get("con_apoderado"):
            persona.append(("Acepta en nombre de la empresa (apoderado)",
                            f'{v(d.get("apoderado_nombre"), "Nombre")} · CC {v(d.get("apoderado_doc"), "Número")}'))
    else:
        persona = [
            ("Nombre", cliente),
            ("Documento", f'{v(d.get("tipo_doc"), "CC / CE")} {v(d.get("num_doc"), "Número")}'),
        ]
    contacto = ("Contacto", f'{v(d.get("tel_cliente"), "Teléfono")} · {v(d.get("correo_cliente"), "Correo")}')
    com_op = ("Comercializador · Operador de red",
              f'{v(d.get("comercializador"), "Comercializador")} · {v(d.get("operador"), "Operador de red")}')

    def cabeza_tarjeta(tipo_icono, texto, chip=None):
        items = [Icono(tipo_icono, 28, fondo=NOCHE, color=LIMA), P(texto, S_CARD_T)]
        anchos = [28, None]
        if chip:
            items.append(chip)
            anchos.append(chip.wrap(W, 100)[0])
        return Fila(items, anchos=anchos, sep=10)

    s.append(Titulo(1, "Tus datos"))
    s.append(Spacer(1, 8))
    if not varias:
        c0 = cuentas[0]
        arrendatario = c0.get("relacion") == "Arrendatario"
        filas_datos = persona + [
            ("NIU (cuenta en tu factura)", v(c0.get("niu"), "NIU")),
        ] + ([("Frontera comercial (código SIC)", v(c0.get("sic"), "Código SIC"))] if (c0.get("sic") or "").strip() else []) + [
            ("Dirección del predio", v(c0.get("direccion"), "Dirección, municipio, departamento")),
            ("Tipo de usuario", v(_tipo_txt(c0), "Residencial / Comercial / Industrial / Oficial")),
            ("¿Pagas contribución de solidaridad?", v(_contrib_txt(c0), "Sí, 20 % / No")),
            com_op,
            ("Tipo de medidor", v(c0.get("medidor"), "Convencional / Bidireccional / Inteligente")),
            ("Relación con el predio", "Arrendatario" if arrendatario else "Propietario"),
        ]
        if arrendatario:
            filas_datos += [
                ("Propietario del predio (autoriza)", v(c0.get("propietario"), "Nombre del propietario")),
                ("Arriendo vigente hasta", v(c0.get("fin_arriendo"), "DD/MM/AAAA")),
            ]
        filas_datos.append(contacto)
        s.append(Caja([cabeza_tarjeta("persona", "Los datos de tu cuenta"), Spacer(1, 12), Campos(filas_datos)],
                      pad=(16, 18, 16, 18)))
    else:
        s.append(Caja([cabeza_tarjeta("persona", "Tus datos", Chip(f"{n} cuentas", tam=8)), Spacer(1, 12),
                       Campos(persona + [com_op, contacto])], pad=(16, 18, 16, 18)))
        s.append(Spacer(1, 12))
        s.append(P("Tus cuentas", S_H3))
        s.append(Spacer(1, 6))
        filas = [[P(h, S_TH) for h in ("#", "NIU", "DIRECCIÓN DEL PREDIO", "TIPO DE USUARIO", "CONTRIBUCIÓN", "PREDIO")]]
        for i, c in enumerate(cuentas):
            filas.append([P(str(i + 1), S_TD), P(v(c.get("niu"), "NIU"), S_TD),
                          P(v(c.get("direccion"), "Dirección"), S_TD), P(v(_tipo_txt(c), "Tipo"), S_TD),
                          P(v(_contrib_txt(c, False), "Sí / No"), S_TD), P(_predio_txt(c), S_TD)])
        s.append(tabla(filas, [W * 0.05, W * 0.12, W * 0.31, W * 0.15, W * 0.15, W * 0.22]))
    s.append(Spacer(1, ESPACIO))

    # ================= 2. Datos de la comunidad =================
    if varias:
        s.append(CondPageBreak(190))
    s.append(Titulo(2, "Datos de la comunidad"))
    s.append(Spacer(1, 8))
    oferente = v(d.get("oferente"), "Razón social y NIT")
    if conformada:
        planta = (f'{v(d.get("tipo_planta"), "Solar fotovoltaica")} · {vn(d.get("kwp"), "___", num, 0)} kWp · '
                  f'{v(d.get("ubicacion_planta"), "Ubicación")}')
        s.append(Caja([
            cabeza_tarjeta("sol", f"Comunidad Energética {comunidad}", Chip("Autogeneración colectiva", tam=8)),
            Spacer(1, 12),
            Campos([
                ("Quién hace esta oferta", oferente),
                ("Representante de la comunidad", v(d.get("representante"), "Nombre y documento")),
                ("Registro ante el Ministerio de Minas y Energía", v(d.get("registro_mme"), "Número de registro / en trámite")),
                ("Contacto del representante", f'{v(d.get("tel_rep"), "Teléfono")} · {v(d.get("correo_rep"), "Correo")}'),
                ("Planta", planta),
                ("Comercializador de la comunidad", v(d.get("comercializador_ce") or d.get("comercializador"),
                                                      "Nombre del comercializador")),
                ("Entrada en operación estimada", v(d.get("entrada_operacion"), "DD/MM/AAAA")),
            ]),
        ], pad=(16, 18, 16, 18)))
    else:
        # La comunidad todavía no existe: se dice quién hace la oferta y que sus datos llegan después.
        s.append(Caja([
            cabeza_tarjeta("sol", f"Comunidad Energética {comunidad}", Chip("En conformación", tam=8)),
            Spacer(1, 12),
            Campos([("Quién hace esta oferta", oferente),
                    ("Tipo de comunidad", "Autogeneración colectiva con energía solar")]),
            Spacer(1, 12),
            Caja([P(escape(TEXTO_EN_CONFORMACION), estilo("conf", fontSize=9.2, leading=13.8, textColor=NOCHE))],
                 fondo=SALVIA, borde=None, radio=10, pad=(11, 14, 11, 14)),
        ], pad=(16, 18, 16, 18)))

    # ================= 3. Consumo =================
    s.append(salto(260))
    fuente = v(d.get("fuente_consumo"), "tu factura y el historial de tu operador de red")
    if not varias:
        x0 = rcs[0]
        s.append(Titulo(3, "Tu consumo de los últimos 12 meses"))
        s.append(Spacer(1, 8))
        meses = cuentas[0].get("meses") or [""] * 12
        consumos = cuentas[0].get("consumos") or [None] * 12
        i_bajo = consumos.index(x0.mes_bajo) if x0 else None
        etiquetas, valores = [], []
        for i in range(12):
            m = meses[i] if i < len(meses) else ""
            etiquetas.append((m, False) if m else ("[Mes/Año]", True))
            k = consumos[i] if i < len(consumos) else None
            valores.append((f"{num(k)} kWh", False) if k is not None else ("[kWh]", True))
        mes_bajo_txt = (f"{escape(x0.mes_bajo_etiqueta)} · {num(x0.mes_bajo)} kWh" if x0
                        else f'{ph("Mes/Año", True)} · {ph("___", True)} kWh')
        promedio_txt = f"{num(x0.promedio)} kWh/mes" if x0 else f'{ph("___")} kWh/mes'
        s.append(Caja([
            P(f"Fuente: {fuente}.", S_MUTED), Spacer(1, 8),
            Meses(etiquetas, valores, i_bajo), Spacer(1, 8),
            Fila([
                Caja([P(f'Mes de menor consumo:&nbsp;&nbsp;<font color="#DCE773"><b>{mes_bajo_txt}</b></font>',
                        estilo("mb", fontSize=9.2, leading=12, textColor=BLANCO))],
                     fondo=NOCHE, borde=None, radio=10, pad=(9, 12, 9, 12), centrar=True),
                Caja([P(f"Consumo promedio:&nbsp;&nbsp;<b>{promedio_txt}</b>",
                        estilo("pr", fontSize=9.2, leading=12, textColor=NOCHE))],
                     fondo=SALVIA, borde=None, radio=10, pad=(9, 12, 9, 12), centrar=True),
            ], sep=8),
        ], pad=(14, 16, 14, 16)))
    else:
        s.append(Titulo(3, "Tu mes de menor consumo en cada cuenta"))
        s.append(Spacer(1, 6))
        s.append(P(f"De los últimos 12 meses de cada cuenta tomamos el mes de menor consumo. Fuente: {fuente}.", S_MUTED))
        s.append(Spacer(1, 8))
        filas = [[P(h, S_TH) for h in ("#", "NIU", "MES DE MENOR CONSUMO", "CONSUMO ESE MES", "ENERGÍA ASIGNADA (80 %)")]]
        for i, (c, x) in enumerate(zip(cuentas, rcs)):
            mes = escape(x.mes_bajo_etiqueta) if x else ph("Mes/Año")
            kwh = f"{num(x.mes_bajo)} kWh" if x else f'{ph("___")} kWh'
            eg = (f"{num(x.energia_garantizada)} kWh/mes" + (" *" if x.con_tope else "")) if x else f'{ph("___")} kWh/mes'
            filas.append([P(str(i + 1), S_TD), P(v(c.get("niu"), "NIU"), S_TD), P(mes, S_TD), P(kwh, S_TD),
                          P(eg, S_TDB)])
        total_txt = f"{num(r.energia_garantizada)} kWh/mes" if r else f'{ph("___")} kWh/mes'
        filas.append([P("", S_TD), P("Total", S_TDB), P("", S_TD), P("", S_TD), P(total_txt, S_TDB)])
        s.append(tabla(filas, [W * 0.06, W * 0.18, W * 0.26, W * 0.22, W * 0.28], total=True))
        if r and any(x.con_tope for x in r.cuentas):
            s.append(Spacer(1, 5))
            s.append(P("* En esta cuenta la energía asignada llega al tope que fija la regulación: ninguna cuenta puede "
                       "recibir el 10 % o más de la energía de la planta. Por eso es menos del 80 %.", S_NOTE))
    s.append(Spacer(1, ESPACIO))

    # ================= 4. La energía que te asignamos =================
    if varias:
        s.append(CondPageBreak(300))
    s.append(Titulo(4, "La energía que te asignamos"))
    s.append(Spacer(1, 8))
    energia_txt = vn(r and r.energia_garantizada, "___")
    s_grande = estilo("eg", fontName=FS, fontSize=15, leading=19, textColor=NOCHE)
    if varias:
        cabeza = [
            P(f"Energía asignada: <font color='#2E7D32'>{energia_txt} kWh al mes</font> en total", s_grande),
            Spacer(1, 6),
            P("A cada una de tus cuentas le asignamos el 80 % de su mes de menor consumo. "
              "El detalle de cada cuenta está en la tabla de la sección 3.", S_BODY),
        ]
        primera = "Si algún mes una cuenta consume menos que eso, recibe lo que consuma ese mes."
    else:
        x0 = rcs[0]
        if x0 and x0.con_tope:
            formula = P(f"Tu mes más bajo es {num(x0.mes_bajo)} kWh. El 80 % serían {num(x0.energia_80)} kWh, pero la "
                        f"regulación no deja que una cuenta reciba el 10 % o más de la energía de la planta. Por eso te "
                        f"asignamos el máximo posible: {num(x0.energia_garantizada)} kWh al mes.", S_BODY)
        else:
            formula = Fila([
                _caja_calculo("Tu mes más bajo", f"{num(x0.mes_bajo)} kWh" if x0 else f'{ph("___")} kWh'),
                Signo("×"),
                _caja_calculo("Cobertura", f"{int(COBERTURA * 100)} %", tipo="salvia"),
                Signo("="),
                _caja_calculo("Energía asignada",
                              f"{num(x0.energia_garantizada)} kWh/mes" if x0 else f'{ph("___", True)} kWh/mes',
                              tipo="oscura"),
            ], anchos=[None, 18, 104, 18, None], sep=4)
        cabeza = [P(f"Energía asignada: <font color='#2E7D32'>{energia_txt} kWh al mes</font>", s_grande),
                  Spacer(1, 10), formula]
        primera = "Si algún mes consumes menos que eso, recibes lo que consumas ese mes."
    s.append(Caja(cabeza + [
        Spacer(1, 12),
        Lista([
            primera,
            "Es lo que te corresponde en un mes promedio. Los kWh de cada mes dependen de lo que genere la planta: "
            "en los meses de más sol pueden ser más y en los de menos sol, menos.",
            "Aplica siempre que la planta pueda entregar su energía a la red. No aplica ante fallas de la red del "
            "operador, fuerza mayor o cambios en la regulación.",
        ], tipo="check", color=VERDE, s=S_BODY, sep=5),
    ], pad=(16, 18, 16, 18)))
    s.append(Spacer(1, 12))

    s.append(P("Cómo te llega esta energía", S_H3))
    s.append(Spacer(1, 8))
    s_t = estilo("pt", fontName=FS, fontSize=10.4, leading=13, textColor=NOCHE)

    def paso_energia(tipo_icono, titulo, texto):
        return Caja([Fila([Icono(tipo_icono, 22), P(titulo, s_t)], anchos=[22, None], sep=8), Spacer(1, 5),
                     P(texto, estilo("pm", fontSize=8.3, leading=11.8, textColor=TEXTO_2))], pad=(10, 12, 10, 12))

    s.append(Fila([
        paso_energia("sol", "La planta genera",
                     "La planta solar de la comunidad entrega su energía a la red. A ti te corresponde tu parte cada mes."),
        Signo("›", ancho=12, tam=20, color=VERDE),
        paso_energia("factura", "Tu factura baja",
                     "Tu comercializador descuenta esos kWh de tu consumo y solo te cobra por ellos el costo de "
                     "comercialización (Cv)."),
        Signo("›", ancho=12, tam=20, color=VERDE),
        paso_energia("baja", "Pagas menos",
                     "Le pagas a la comunidad esos kWh a su precio, que es menor a lo que pagas hoy por kWh."),
    ], anchos=[None, 12, None, 12, None], sep=4))

    # ================= 5. Lo que pagas y lo que ahorras =================
    s.append(salto(300))
    s.append(Titulo(5, "Lo que pagas y lo que ahorras"))
    s.append(Spacer(1, 8))
    cv_txt = f"{vn(d.get('cv'), '$___', pesos, 2)} /kWh"
    forma_pago = v(d.get("forma_pago"), "Cobro mensual de la comunidad / en la factura del comercializador")
    x0 = rcs[0]

    # Tarjeta oscura con el ahorro (como "Ahorro estimado al año" del Figma)
    s_lab = estilo("hl", fontName=FB, fontSize=9.6, leading=12, textColor=CLARO_3)
    izquierda = pila([
        P("Ahorro estimado al año" + (", todas tus cuentas" if varias else ""), s_lab), Spacer(1, 6),
        P(vn(r and r.ahorro_anio, "$___", pesos, oscuro=True),
          estilo("hv", fontName=FB, fontSize=32, leading=36, textColor=LIMA)),
        Spacer(1, 8),
        Chip(f'{plano(r and r.ahorro_mes, "$___", pesos)} cada mes', fondo=BLANCO, alfa=0.10, color=BLANCO,
             fuente=FR, tam=10, alto=20),
    ])
    if varias:
        derecha = pila([
            P("Energía asignada", s_lab), Spacer(1, 6),
            P(f"{vn(r and r.energia_garantizada, '___', oscuro=True)} kWh al mes",
              estilo("hd", fontName=FS, fontSize=18, leading=23, textColor=BLANCO)),
            Spacer(1, 4),
            P(f"sumando tus {n} cuentas. Ahorro por kWh y precio de cada cuenta en la tabla de abajo.", S_D_SMALL),
        ])
    else:
        pct = escape(porc(x0.ahorro_pct_kwh)) if x0 else ph("__ %", True)
        derecha = pila([
            P("Ahorro por cada kWh asignado", s_lab), Spacer(1, 6),
            P(vn(x0 and x0.ahorro_kwh, "$___", pesos, 2, oscuro=True),
              estilo("hd", fontName=FS, fontSize=22, leading=26, textColor=BLANCO)),
            Spacer(1, 4),
            P(f'Es <font color="#FFFFFF"><b>{pct} menos</b></font> de lo que pagas hoy por cada kWh, sobre los '
              f'<font color="#FFFFFF"><b>{energia_txt} kWh</b></font> que te asignamos cada mes.', S_D_SMALL),
        ])
    linea_v = Caja([Spacer(1, 1)], fondo=BLANCO, alfa=0.16, borde=None, radio=0, pad=(0, 0, 0, 0))
    s.append(Caja([Fila([izquierda, linea_v, derecha], anchos=[None, 0.8, 200], sep=20)],
                  fondo=NOCHE, borde=None, pad=(16, 20, 16, 20)))
    s.append(Spacer(1, 10))

    if not varias:
        # "Cómo se calcula": cuentas paso a paso con los valores de la oferta
        contrib = None
        if x0:
            contrib = "con la contribución (20 %) incluida." if x0.contribucion else "no pagas contribución."
        fila1 = Fila([
            _caja_calculo("Precio de la comunidad por kWh (valor inicial)",
                          vn(x0 and x0.precio_ce, "$___", pesos, 2), tipo="salvia"),
            Signo("+"),
            _caja_calculo("Costo de comercialización (Cv) que sigue cobrando tu comercializador", cv_txt.replace(" /kWh", "")),
            Signo("="),
            _caja_calculo("Total que pagas por cada kWh asignado", vn(x0 and x0.total_kwh, "$___", pesos, 2), tipo="borde"),
        ], anchos=[None, 16, None, 16, None], sep=4)
        fila2 = Fila([
            _caja_calculo("Lo que pagas hoy por cada kWh", vn(x0 and x0.paga_hoy_kwh, "$___", pesos, 2), contrib),
            Signo(MENOS),
            _caja_calculo("Total por cada kWh asignado", vn(x0 and x0.total_kwh, "$___", pesos, 2)),
            Signo("="),
            _caja_calculo("Tu ahorro por kWh", vn(x0 and x0.ahorro_kwh, "$___", pesos, 2, oscuro=True), tipo="oscura"),
        ], anchos=[None, 16, None, 16, None], sep=4)
        pago = Fila([P("Cómo se paga", S_LABEL), P(forma_pago, S_VALUE)], anchos=[90, None], sep=8)
        s.append(Caja([
            Fila([P("Cómo se calcula", estilo("cc", fontName=FB, fontSize=12.5, leading=15, textColor=NOCHE)),
                  Chip("Pagas solo los kWh que la comunidad te asigna cada mes", tam=8)],
                 anchos=[None, Chip("Pagas solo los kWh que la comunidad te asigna cada mes", tam=8).wrap(W, 99)[0]]),
            Spacer(1, 10), fila1, Spacer(1, 8), fila2, Spacer(1, 10), pago,
        ], pad=(15, 16, 15, 16)))
    else:
        filas = [[P(h, S_TH) for h in ("#", "NIU", "ENERGÍA ASIGNADA", "HOY PAGAS POR kWh",
                                       "PRECIO COMUNIDAD POR kWh", "AHORRO POR kWh", "AHORRO AL MES", "AHORRO AL AÑO")]]
        for i, (c, x) in enumerate(zip(cuentas, rcs)):
            def m(valor, dec=0):
                return escape(pesos(valor, dec)) if x else ph("$___")
            filas.append([
                P(str(i + 1), S_TD), P(v(c.get("niu"), "NIU"), S_TD),
                P(f"{num(x.energia_garantizada)} kWh/mes" if x else f'{ph("___")} kWh/mes', S_TD),
                P(m(x and x.paga_hoy_kwh, 2), S_TD), P(m(x and x.precio_ce, 2), S_TD),
                P(m(x and x.ahorro_kwh, 2), S_TD), P(m(x and x.ahorro_mes), S_TD), P(m(x and x.ahorro_anio), S_TDB),
            ])
        filas.append([
            P("", S_TD), P("Total", S_TDB),
            P(f"{num(r.energia_garantizada)} kWh/mes" if r else f'{ph("___")} kWh/mes', S_TDB),
            P("", S_TD), P("", S_TD), P("", S_TD),
            P(vn(r and r.ahorro_mes, "$___", pesos), S_TDB), P(vn(r and r.ahorro_anio, "$___", pesos), S_TDB),
        ])
        s.append(tabla(filas, [W * 0.04, W * 0.11, W * 0.14, W * 0.12, W * 0.13, W * 0.11, W * 0.17, W * 0.18], total=True))
        s.append(Spacer(1, 10))
        s.append(Caja([Campos([
            ("Costo de comercialización (Cv) que sigue cobrando tu comercializador", cv_txt),
            ("Cómo se paga", forma_pago),
        ])], pad=(12, 16, 12, 16)))
    s.append(Spacer(1, 10))

    # Cobros que NO se hacen: se muestran fijos en $0 para resaltar la oportunidad de entrar.
    if varias:
        s.append(CondPageBreak(170))
    renglones = []
    for concepto, nota in SIN_COSTO:
        renglones.append(Fila([
            P(concepto, estilo("sc", fontSize=9.2, leading=12.5, textColor=TINTA)),
            Chip("$0", fondo=LIMA, color=NOCHE, fuente=FB, tam=8.8, alto=17, pad_x=9),
            P(escape(nota), estilo("scn", fontSize=8.4, leading=11.5, textColor=TEXTO_2)),
        ], anchos=[None, 30, 190], sep=10))
    s.append(Caja([P("Lo que no te cobramos", S_H3), Spacer(1, 8)]
                  + [x for rr in renglones for x in (rr, Spacer(1, 6))][:-1],
                  pad=(14, 16, 14, 16)))
    s.append(Spacer(1, 12))
    s_nota = estilo("nn", fontSize=7.9, leading=11.6, textColor=TEXTO_2)
    s.append(Fila([
        P(f"<b>Es un estimado.</b> Ahorro por kWh = lo que pagas hoy por kWh {MENOS} (precio de la comunidad + Cv). "
          "Ahorro al mes = energía asignada × ahorro por kWh. Ahorro al año = ahorro al mes × 12."
          + (" Se calcula para cada cuenta y se suman." if varias else ""), s_nota),
        P("Pagas los kWh que la comunidad te asigna cada mes. El precio por kWh de la comunidad se puede reajustar "
          "en el mismo porcentaje en que cambie la tarifa de tu comercializador.", s_nota),
    ], sep=24))

    # ================= 6. Qué necesitas para entrar =================
    s.append(Spacer(1, ESPACIO))
    s.append(salto(150))   # con varias cuentas puede empezar debajo de la sección 5 y seguir en la otra página
    s.append(Titulo(6, "Qué necesitas para entrar"))
    s.append(Spacer(1, 8))
    if empresa:
        docs = "certificado de Cámara de Comercio de la empresa y cédula del representante legal"
        if d.get("con_apoderado"):
            docs += "; el poder y la cédula de quien acepta"
    else:
        docs = "tu cédula"
    docs += "; " + ("una factura reciente de cada cuenta" if varias else "una factura reciente")
    requisitos = [
        f'Ser usuario del servicio de energía con NIU activo {v(d.get("req_al_dia"), "y estar al día con tu factura")}'
        + (", en cada cuenta. El NIU es el número que identifica cada cuenta de energía: los de tus cuentas están "
           "en la tabla de la sección 1 y en cada factura." if varias else
           f". El NIU es el número que identifica tu cuenta de energía; el tuyo es "
           f"{v(cuentas[0].get('niu'), 'NIU')} y aparece en tu factura."),
        ("Que todas tus cuentas estén en el mismo mercado de comercialización y conectadas" if varias
         else "Que tu predio esté en el mismo mercado de comercialización y conectado")
        + f' a la misma red de distribución que la planta ({v(d.get("operador"), "operador de red")}).',
        ("Que tus cuentas tengan" if varias else "Que tu cuenta tenga")
        + f' el mismo comercializador de la comunidad: '
          f'{v(d.get("comercializador_ce") or d.get("comercializador"), "Comercializador")}. '
          f'No tienes que cambiarte de comercializador.',
        "Que tu medidor cumpla los requisitos de medición de la norma (Código de Medida, Res. CREG 038 de 2014). "
        f"Si no los cumple, {MEDIDOR}.",
        "Autorizar que la comunidad y el comercializador usen tu información de consumo para la liquidación.",
        f"<b>Documentos:</b> {docs}.",
    ]
    if arrendadas:
        requisitos.append(
            ("<b>En las cuentas arrendadas:</b> " if varias else "<b>Como arrendatario:</b> ")
            + "el contrato de arriendo y la autorización firmada del propietario para incluir la cuenta en la comunidad. "
              "Aceptas y firmas tú; el propietario solo firma la autorización.")
    s.append(Caja([Lista(requisitos, tipo="check", color=VERDE, s=S_LISTA, sep=5)], pad=(13, 18, 13, 18)))
    s.append(Spacer(1, ESPACIO))

    # ================= 7. Condiciones de la oferta =================
    s.append(CondPageBreak(200))
    s.append(Titulo(7, "Condiciones de la oferta"))
    s.append(Spacer(1, 8))
    valida_hasta = v(d.get("valida_hasta"), "DD/MM/AAAA")
    condiciones = [
        f"<b>Oferta en firme:</b> sus condiciones no cambian hasta el {valida_hasta}.",
        "<b>Aceptarla no requiere firma.</b> Con tu aceptación quedan acordadas estas condiciones; los documentos "
        "que firmes después las formalizan y no las cambian.",
        "<b>Ahorro:</b> las cifras de ahorro son estimadas: dependen de la tarifa de tu comercializador, que "
        "cambia mes a mes, y de la energía que genere la planta.",
        f'<b>Entrada en operación:</b> si la planta no empieza a entregarte energía antes del '
        f'{v(d.get("fecha_limite_inicio"), "DD/MM/AAAA")}, puedes elegir: esperar hasta {MESES_ESPERA} meses más '
        f'con las mismas condiciones, o desistir sin ningún costo. Si pasado ese tiempo aún no empieza, también '
        f'puedes desistir sin costo.',
        f"<b>Permanencia y salida:</b> {PERMANENCIA[0].upper() + PERMANENCIA[1:]}. {RETIRO}."
        + (" Aplica a cada cuenta: puedes retirar una o varias." if varias else ""),
    ]
    if empresa:
        condiciones.append("<b>Quién acepta:</b> quien acepta en nombre de la empresa declara que tiene facultades "
                           "para hacerlo, según el certificado de Cámara de Comercio.")
    if arrendadas:
        condiciones.append(f"<b>Si tu arriendo termina antes:</b> {FIN_ARRIENDO}.")
    condiciones += [
        "<b>Marco normativo:</b> la comunidad se rige por el Decreto 2236 de 2023, las Resoluciones CREG 174 de "
        "2021 y 101 072 de 2025, y las normas que las modifiquen. Conservas tus derechos como usuario de "
        "servicios públicos.",
        f'<b>Datos personales:</b> tratamos tu información conforme a la Ley 1581 de 2012. Política de '
        f'tratamiento: {v(d.get("enlace_datos"), "enlace")}.',
    ]
    s.append(Caja([Lista(condiciones, tipo="flecha", color=VERDE, s=S_LISTA, sep=5)], pad=(13, 18, 13, 18)))

    # ================= 8. Cómo aceptar (página oscura, como "Siguiente paso" del Figma) =================
    s.append(NextPageTemplate("oscura"))
    s.append(PageBreak())
    s.append(Titulo(8, "Cómo aceptar y qué sigue", oscuro=True, rotulo="SECCIÓN 08 · SIGUIENTE PASO"))
    s.append(Spacer(1, 10))
    s.append(Chip("Aceptarla no requiere firma: con tu respuesta quedan acordadas estas condiciones.",
                  fondo=LIMA, color=NOCHE, fuente=FS, tam=8.8, alto=22, pad_x=12, icono_tipo="check"))
    s.append(Spacer(1, 12))

    pasos = [
        ("PASO 1", f"ANTES DEL {plano(responde, 'DD/MM')}", "Responde",
         f"Acepta o rechaza antes del {v(responde, 'DD/MM', True)} por WhatsApp o correo."),
        ("PASO 2", "TÚ ELIGES", "Elige cómo vincularte",
         "Mandato, o PPA + acuerdo de la comunidad. Te enviamos los documentos."),
        ("PASO 3", "TÚ FIRMAS", "Firma", "Firmas los documentos del camino que elegiste."),
        ("PASO 4", "LO HACEMOS NOSOTROS", "Registro",
         "Registramos " + ("tus cuentas" if varias else "tu cuenta") + " en la comunidad e informamos a tu comercializador."),
        ("PASO 5", f'DESDE EL {d["fecha_inicio"]}' if (d.get("fecha_inicio") or "").strip() else "AL ARRANCAR LA PLANTA",
         "Empiezas",
         f'Recibes tu energía desde el {escape(d["fecha_inicio"])}.' if (d.get("fecha_inicio") or "").strip()
         else "Recibes tu energía desde el primer mes en que opere la comunidad."),
    ]
    for i, (paso, cuando, titulo, texto) in enumerate(pasos):
        ultimo = i == len(pasos) - 1
        etiqueta = Caja([
            P(paso, estilo("ps1", fontName=FB, fontSize=7.6, leading=10, textColor=LIMA)),
            P(cuando, estilo("ps2", fontName=FB, fontSize=6.6, leading=9, textColor=CLARO_1 if ultimo else CLARO_3)),
        ], fondo=NOCHE if ultimo else LIMA, alfa=1 if ultimo else 0.12, borde=None, radio=8,
            pad=(6, 9, 6, 9), centrar=True)
        if ultimo:
            texto = texto.replace("#C2F8C4", "#2E7D32")
        cuerpo = pila([
            P(titulo, estilo("pt1", fontName=FS, fontSize=11, leading=14, textColor=NOCHE if ultimo else BLANCO)),
            Spacer(1, 2),
            P(texto, estilo("pt2", fontSize=8.8, leading=12.4, textColor=NOCHE if ultimo else CLARO_2)),
        ])
        s.append(Caja([Fila([etiqueta, cuerpo], anchos=[132, None], sep=16)],
                      fondo=LIMA if ultimo else BLANCO, alfa=1 if ultimo else 0.05,
                      borde=None if ultimo else BLANCO, borde_alfa=0.12, pad=(9, 12, 9, 10)))
        s.append(Spacer(1, 6))
    s.append(Spacer(1, 8))

    # Recuadros finales: aceptar o rechazar + canales + asesor + datos de la oferta
    quien = ("el nombre y la cédula de quien acepta, el NIT de la empresa" if empresa
             else "tu nombre, tu documento")
    aceptar = Caja([
        P("¿Aceptas o rechazas esta oferta?", estilo("ac1", fontName=FS, fontSize=14, leading=18, textColor=NOCHE)),
        Spacer(1, 6),
        P(f'Escríbenos antes del <b>{v(d.get("valida_hasta"), "DD/MM/AAAA")}</b> e indica {quien} y '
          f'si aceptas o rechazas la oferta N.º <b>{v(d.get("numero"), "0000")}</b>.'
          + (" La respuesta vale para todas las cuentas de esta oferta." if varias else "")
          + " Si no respondes, la oferta vence sin ningún costo para ti.",
          estilo("ac2", fontSize=9, leading=13, textColor=NOCHE)),
    ], fondo=LIMA, borde=None, pad=(15, 16, 15, 16))
    s_cl = estilo("cl1", fontName=FB, fontSize=7, leading=9, textColor=LIMA)
    s_cv = estilo("cl2", fontName=FS, fontSize=11, leading=14, textColor=BLANCO)
    canales = Caja([
        P("WHATSAPP", s_cl), Spacer(1, 2), P(v(d.get("whatsapp"), "número", True), s_cv), Spacer(1, 10),
        P("CORREO", s_cl), Spacer(1, 2), P(v(d.get("correo_ce"), "correo", True), s_cv),
    ], fondo=BLANCO, alfa=0.05, borde=BLANCO, borde_alfa=0.12, pad=(15, 16, 15, 16), centrar=True)
    s.append(Fila([aceptar, canales], anchos=[None, 200], sep=9))
    s.append(Spacer(1, 9))

    asesor = Caja([
        P("Tu asesor", estilo("as0", fontName=FS, fontSize=11.5, leading=14, textColor=NOCHE)), Spacer(1, 4),
        Renglones([
            ("Nombre", v(d.get("asesor"), "Nombre del asesor")),
            ("Cargo", v(d.get("cargo_asesor"), "Cargo")),
            ("Teléfono", v(d.get("tel_asesor"), "Teléfono")),
            ("Correo", v(d.get("correo_asesor"), "Correo electrónico")),
        ], tam=8.6),
    ], fondo=BLANCO, borde=None, pad=(14, 16, 12, 16))
    tu_oferta = Caja([
        P("Tu oferta", estilo("to0", fontName=FS, fontSize=11.5, leading=14, textColor=BLANCO)), Spacer(1, 4),
        Renglones([
            ("Oferta N.º", v(d.get("numero"), "0000", True)),
            ("Emitida", v(d.get("emision"), "DD/MM/AAAA", True)),
            ("Válida hasta", v(d.get("valida_hasta"), "DD/MM/AAAA", True)),
            ("Comunidad", v(d.get("comunidad"), "Nombre de la comunidad", True)),
        ], oscuro=True, tam=8.6),
    ], fondo=BLANCO, alfa=0.05, borde=BLANCO, borde_alfa=0.12, pad=(14, 16, 12, 16))
    s.append(Fila([asesor, tu_oferta], sep=9))
    s.append(Spacer(1, 10))
    s.append(P(f'Comunidad Energética {v(d.get("comunidad"), "Nombre de la comunidad", True)} · '
               f'{v(d.get("oferente"), "Razón social y NIT de quien hace la oferta", True)}', S_D_SMALL))

    doc.build(s, canvasmaker=lienzo_con_pie(f"Oferta N.º {numero}"))
    return buf.getvalue()
