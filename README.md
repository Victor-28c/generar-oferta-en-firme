# Generador de la oferta en firme

App de Streamlit que pide a mano los datos de la oferta en firme, muestra los cálculos y
las alertas, y con un botón genera el PDF. Lo que se deje vacío sale en el PDF como
**[corchete] verde**.

Más adelante los datos saldrán de escanear las facturas y del CRM; por ahora se escriben a mano.

## La oferta cambia según el caso

Es una sola oferta que cambia según tres cosas:

| | Qué cambia |
|---|---|
| **Persona natural o empresa** | Empresa: razón social, NIT, representante legal y su cédula (o apoderado). Pide Cámara de Comercio; acepta el representante legal. |
| **Una cuenta o varias** | Cada cuenta (NIU) es un usuario de la comunidad: se calcula por separado y se suma. Con varias, la sección 3 muestra solo el **mes de menor consumo de cada cuenta** y se asigna el 80 % de cada una; la sección 5 trae una tabla por cuenta y el total. |
| **Propietario o arrendatario** (por cuenta) | Arrendatario: nombre del propietario, fecha de fin del arriendo, pide contrato de arriendo + autorización firmada del propietario, y la condición de qué pasa si el arriendo termina. |

## Textos de la oferta (ajustes por comentarios, 30-nov-2026)

- **"Energía asignada"** en vez de "garantizada" (es la palabra de la factura, Res. CREG 101 072 Art. 22). La
  oferta aclara que los kWh de cada mes dependen de lo que genere la planta.
- Sección 2 se llama **"Datos de la comunidad"** y dice **quién hace la oferta** (razón social y NIT).
- Sección 5 trae la tabla **"Lo que no te cobramos"**, fija en $0: cuota de administración, aporte de
  ingreso y obra o instalación en el predio.
- Sección 6 explica el **NIU** (y muestra el del cliente) y el **medidor**: tiene que cumplir los requisitos de
  medición de la norma (Res. CREG 101 072 Art. 8 lit. g → Res. CREG 174 Art. 19 lit. b → Código de Medida). Para una
  cuenta que solo consume son los requisitos mínimos de la Res. CREG 038 de 2014; si su medidor no los cumple, lo
  cambiamos nosotros sin costo (v6).
- Sección 7: si la planta se atrasa, el cliente puede **esperar hasta 3 meses** con las mismas condiciones o
  **desistir sin costo**.

## Política comercial fija en la oferta (v6, 11-dic-2026)

Ya no se escriben en la app; están arriba en `pdf_oferta.py` y solo se cambian ahí:

- **Permanencia y salida:** se puede retirar cuando quiera, avisando con 3 meses de anticipación; mientras se
  completa el trámite sigue en la comunidad y paga su energía (términos y condiciones del ACE, cl. 8; Res.
  CREG 101 072, Art. 10 parágrafo y Art. 11 num. 2). La oferta no menciona el ACE.
- **Medidor:** si no cumple la norma, lo cambiamos nosotros sin costo para el cliente.
- **Compensación:** no se menciona.
- **Comercializador:** "tu cuenta tiene el mismo comercializador de la comunidad; no tienes que cambiarte"
  (no se envían ofertas a clientes con otro comercializador).
- **Canales para aceptar:** salen por defecto el WhatsApp 301 982 9141 y el correo colombia@wepower.com.co
  (se pueden cambiar en la pestaña 6).
- **Comunidad sin conformar:** casilla en la pestaña 4. Sin marcar, la sección 2 solo dice quién hace la oferta
  y "Estamos conformando tu comunidad energética. Cuando termine este proceso, te compartiremos sus datos." El
  nombre sale como "We Club" si no se escribe otro.
- **Fecha de inicio:** opcional; si se deja vacía dice "desde el primer mes en que opere la comunidad".
- **Código SIC:** si no se escribe, esa fila no sale.

## Diseño del PDF (v4, tomado del Figma "Design-WEWIN")

- Tamaño **carta**, como el Figma. Marca **We Club**: logo, franja de 3 colores arriba (verde noche `#052C16`,
  verde `#4CAE4F`, lima `#DCE773`), letra **Inter** (y ABeeZee para el logo).
- Página 1 **oscura**: saludo con el nombre del cliente, 3 cifras (energía asignada, precio, ahorro al año),
  recuadro lima con la fecha para responder, tarjeta de la oferta y tarjeta del asesor.
- Páginas claras con tarjetas redondeadas para las secciones 1 a 7. En la 5, tarjeta oscura con el ahorro y
  "Cómo se calcula" paso a paso (precio + Cv = total; lo que pagas hoy − total = ahorro por kWh).
- Última página **oscura**: sección 8 con los 5 pasos, aceptar o rechazar, canales y asesor.
- El contenido es el mismo de la v3; solo cambió el diseño. No se copiaron del Figma frases que la oferta no
  puede prometer todavía (por ejemplo "medidor inteligente sin costo" o cifras de MW y proyectos).
- La carpeta `fuentes/` tiene las letras (licencia libre OFL). Si no se sube, el PDF sale igual con Helvetica.

## Los cálculos (por cada cuenta)

1. Mes más bajo = el menor de los 12 meses de esa cuenta.
2. Energía asignada = el 80 % del mes más bajo. Si eso pasa del 9,9 % de la generación
   de la planta, se asigna el tope de 9,9 % (la norma pide PDE < 10 % por cuenta).
3. Precio de la comunidad = CU de la cuenta × (1 − descuento) − Cv.
4. Total que paga por kWh de la comunidad = precio + Cv.
5. Lo que paga hoy por kWh = CU × (1 + contribución), con contribución 20 % o 0.
6. Ahorro por kWh = lo que paga hoy − total por kWh = CU × (contribución + descuento).
7. Ahorro al mes = energía asignada × ahorro por kWh; al año × 12.
8. PDE de la cuenta = energía garantizada ÷ generación de la planta.

Con varias cuentas, la energía y el ahorro del cliente son la **suma** de las cuentas. El
descuento es el mismo para todas; si el CU cambia entre cuentas, el precio también, y la oferta
dice "desde $X".

## Revisiones

**No deja calcular** si a una cuenta le faltan meses o el CU, si falta el Cv o si el Cv no es menor
que el CU. Mientras tanto, el PDF sale con las cifras en [corchetes].

**No deja generar la oferta** (el botón se apaga) si el precio por kWh de alguna cuenta queda por fuera
de sus límites:

- **Mínimo:** $641,61/kWh (`PISO_PRECIO`), el mismo para todas las cuentas.
- **Máximo:** el precio con el que el cliente todavía ahorra el 10 % de lo que paga hoy por kWh
  (`AHORRO_MINIMO`): precio ≤ CU × (1 + contribución) × 0,90 − Cv. Cambia en cada cuenta, porque el CU
  sale de su factura. Ejemplo con CU $915 y Cv $130: con contribución, $858,20; sin contribución, $693,50.
  Como hoy el precio sale de un descuento sobre el CU (0 % o más), con contribución el máximo real es
  CU − Cv = $785.
- Si en una cuenta el máximo queda por debajo del mínimo (CU bajo), no hay precio posible y tampoco se genera.

La app muestra el rango permitido de cada cuenta (en pesos y en descuento). **Solo alguien con acceso
autorizado puede cambiar esos dos límites** en `calculos.py`.

**Avisa** (se puede generar igual), por cuenta: consumo promedio menor a 4.500 kWh/mes (RN-011);
mes más bajo menor al 60 % del promedio; residencial estrato 1, 2 o 3 (subsidio); cuenta con tope de
9,9 %. Y por cliente: si la suma de los PDE de sus cuentas da más de 100 % (no cabe en una sola
comunidad; el asesor decide, por ejemplo, repartir sus cuentas entre dos comunidades). En todos los
avisos decide el asesor.

**Pendiente (CRM):** antes de generar la oferta en firme se necesitará la aprobación de alguien con
autorización. Por ahora se genera sin ese paso (está anotado en `app.py`, junto al botón).

## Nota: valores que el asesor podrá editar

Algunos valores de la oferta (por ejemplo el descuento y el precio por kWh) los podrá editar el
asesor comercial en el CRM antes de enviar la oferta al cliente. Eso no se hace en esta app: aquí
se calcula la propuesta inicial.

## Archivos

| Archivo | Qué hace |
|---|---|
| `app.py` | La pantalla: pestañas para llenar los datos, cálculos, botón para generar el PDF |
| `calculos.py` | Las cuentas y las revisiones (no dibuja nada) |
| `pdf_oferta.py` | Dibuja el PDF con ReportLab (no hace cuentas), con el diseño We Club |
| `fuentes/` | Letras Inter y ABeeZee (.ttf) que usa el PDF, con su licencia |
| `formato.py` | Números y fechas en formato colombiano |
| `requirements.txt` | Librerías: `streamlit`, `reportlab` |
| `.streamlit/config.toml` | Colores verdes de la app (tiene que estar dentro de la carpeta `.streamlit`) |

## Correrla en el computador

```bash
pip install -r requirements.txt
streamlit run app.py
```

En la barra de la izquierda están los ejemplos: **una cuenta** y **empresa con 3 cuentas** (una arrendada).

## Publicarla en Streamlit Cloud

1. Sube esta carpeta a un repositorio de GitHub.
2. Entra a https://share.streamlit.io con tu cuenta de GitHub.
3. **Create app** → escoge el repositorio, la rama y `app.py` como archivo principal → **Deploy**.

## Pendiente

- **Contribución:** hoy se escoge a mano por cuenta; se llenará al escanear la factura.
- **Consumo de 12 meses y CU:** hoy se escriben a mano; saldrán de la factura y del portal del operador.
- **Datos fijos que faltan** (en `pdf_oferta.py`, arriba): `OFERENTE` (razón social y NIT de quien hace la
  oferta) y `ENLACE_DATOS` (política de tratamiento de datos). Mientras estén vacíos salen en [corchete].
- **Fin del arriendo:** por ahora dice que puede retirar esa cuenta avisando con 3 meses de anticipación
  (`FIN_ARRIENDO`); falta confirmarlo.
