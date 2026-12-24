<p align="center">
  <a href="https://pivotek.mx"><img src="assets/pivotek-logo.svg" alt="PIVOTEK" width="200"></a>
</p>

<p align="center">
  <img src="assets/banner.svg" alt="verifica-citas: revisa las citas legales de tu escrito" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Español</b>
</p>

<p align="center">
  <a href="https://github.com/BEG-lag/verifica-citas/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/BEG-lag/verifica-citas/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://beg-lag.github.io/verifica-citas/"><img alt="Sitio web" src="https://img.shields.io/badge/web-GitHub%20Pages-cfff45?labelColor=0a0c10"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-ffb648?labelColor=0a0c10">
  <a href="https://github.com/BEG-lag/leyes-mx"><img alt="Datos: leyes-mx" src="https://img.shields.io/badge/datos-leyes--mx-7fd8ff?labelColor=0a0c10"></a>
  <a href="LICENSE"><img alt="Licencia: MIT" src="https://img.shields.io/badge/licencia-MIT-eceee6?labelColor=0a0c10"></a>
</p>

# verifica-citas

**Revisa las citas legales de tu escrito y te dice qué tan exacta es.** Abre una demanda, un
dictamen o un contrato. La herramienta busca cada cita a una ley federal mexicana, la compara con
el texto que había **en la fecha que elijas** (por omisión, hoy) y te devuelve el `.docx` con un
comentario de Word en cada cita que debes revisar: la que se reformó, la derogada y la que no
existe.

### [Pruébala en tu navegador →](https://beg-lag.github.io/verifica-citas/)

Gratis, sin cuenta y sin subir nada: tu texto no sale del navegador.

<!-- cifras:inicio -->
| Medido a ciegas, con frases al azar | Primeras 36 leyes | Otras 282 leyes |
| --- | ---: | ---: |
| Citas que encuentra | **94.7%** | **84.2%** |
| Con la ley y el estado correctos | 88.9% | 79.8% |
| De lo que marca, cuánto sí es una cita | 97.3% | 97.1% |

Conoce **322 leyes federales**, 245 con versiones anteriores, 138 reglamentos y 349 códigos y leyes de los 32 estados; estos dos últimos sólo se han medido en una prueba pequeña. Lo que no marca no está comprobado: úsala como segunda lectura, no como la última. [Método y fallas conocidas](https://beg-lag.github.io/verifica-citas/exactitud.html).
<!-- cifras:fin -->

**En la web son dos verificadores.** El [federal](https://beg-lag.github.io/verifica-citas/) y el [estatal](https://beg-lag.github.io/verifica-citas/estatal.html), que está en prueba: sólo tiene el texto más reciente de cada ley, no es una fuente oficial y puede faltarle una reforma reciente. Cada uno manda al otro las citas que no le tocan. El programa de terminal revisa las dos clases a la vez.

<!-- demo:start -->
<p align="center">
  <img src="assets/demo.gif" alt="Animación del sitio: se abre en el navegador una demanda laboral en .docx y se verifica al 01-06-2020; cada cita recibe un estado, el artículo 123, apartado A, fracción IV, de la Constitución muestra el texto de 2020 junto al vigente desde la reforma de la jornada de cuarenta horas del 03-03-2026, se descarga el .docx con comentarios y Word muestra cada comentario sobre su cita." width="100%">
</p>
<p align="center"><sub>Corrida real, sin maquetas, grabada con una versión anterior de la página: el sitio con un .docx verificado al 01-06-2020 y después el archivo descargado, abierto en Word. <a href="assets/demo.mp4">Versión MP4</a>.</sub></p>
<!-- demo:fin -->

> [!IMPORTANT]
> No oficial. No constituye opinión legal ni asesoría fiscal. Sólo el *Diario Oficial de la
> Federación* es fuente auténtica; valida cualquier conclusión contra la publicación oficial y
> con la autoridad competente.

## Qué marca

| Estado | Significado |
| --- | --- |
| **Sin reforma posterior registrada** | El artículo (o la fracción, inciso o apartado citado) está en el texto de la fecha y el archivo no registra cambios desde entonces. No equivale a «vigente»: confírmalo en la fuente oficial. |
| **Al texto le falta una reforma** | El artículo está en el texto, pero al archivo le falta una reforma ya publicada y no se sabe si toca ese artículo. |
| **Una reforma lo cambia el [fecha]** | Está en el texto, pero un decreto ya publicado lo cambia a partir de esa fecha, que todavía no llega. |
| **Entra en vigor el [fecha]** | La ley es nueva y todavía no regía en la fecha elegida. |
| **Reformado después de la fecha** | Estaba en el texto de la fecha, pero una versión posterior lo cambió o lo derogó. Quizá debas actualizar la cita. |
| **Aparece como derogado** | En la fecha dice «Se deroga». Si dejó de estar, dice «Ya no aparece en el texto»; si es la ley completa, «Aparece como abrogado». |
| **Invalidado por la Suprema Corte** | Una nota del propio texto dice que la Corte declaró inválido el artículo o la ley completa. |
| **Una parte está invalidada** | La Corte declaró inválida una parte del artículo, no todo. El aviso dice cuál, si se sabe. |
| **No está en el texto consultado** | El texto del archivo no tiene ese artículo o esa fracción en la fecha. Suele ser una errata de número o de ley. |
| **Hay una reforma que este texto no incluye** | Un decreto ya publicado cambia, agrega o deroga ese artículo y el archivo aún no lo tiene. La cita no se verificó. |
| **Fuera del archivo** | No es una de las leyes que conoce (por ejemplo, una NOM) o no hay versión archivada para esa fecha. La cita no se verificó. |
| **Ley no identificada** | La cita no dice de qué ley es («de esta Ley»). Indica una ley por omisión. |

Lee las fechas como las escribe un abogado: `artículo 47 de la LFT vigente hasta el 30 de
noviembre de 2012` se verifica en esa fecha y no en la del documento, y
`de la Ley del Impuesto sobre la Renta que se abroga` se reporta como la ley abrogada, no como la
vigente. En las leyes que sustituyeron a otra del mismo nombre (LISR 2014, Ley de Amparo 2013,
LFCE 2014, LFPDPPP 2025), una fecha anterior a la entrada en vigor de la nueva sale como *fuera
del archivo*, porque entonces la cita se refiere a la ley anterior.

También avisa cuando entre la versión archivada que usó y tu fecha se publicaron reformas sin
copia propia, cuando una abreviatura es ambigua (`LIE` hoy es la *Ley de Inversión Extranjera*,
pero se usaba para la abrogada *Ley de la Industria Eléctrica*) y cuando se cita un párrafo (los
párrafos se muestran, no se verifican por separado).

## Tesis del SJF

Además de los artículos, reconoce las **tesis y jurisprudencias** citadas: claves de la Suprema
Corte (`2a./J. 58/2010`, `1a. CCLXXIV/2016 (10a.)`, `P./J. 11/2021 (11a.)`), de tribunales
colegiados (`I.4o.C.3 K (11a.)`, `XVI.1o.A. J/12 (10a.)`), de plenos de circuito y regionales
(`PC.I.A. J/123 A (10a.)`), y el **registro digital** (`Registro digital: 2023456`,
`No. Registro: 168,124`). Empareja la clave con su registro aunque vayan separados por la
transcripción de la tesis o en el orden de la ficha copiada del SJF.

| Estado | Significado |
| --- | --- |
| **Con registro digital** | Trae registro de 5 a 7 dígitos y se enlaza su ficha en el Semanario Judicial (`sjf2.scjn.gob.mx/detalle/tesis/<registro>`). |
| **Sin registro digital** | Se reconoció la clave, pero no su registro. Agrégalo para que el lector abra la tesis directo. |
| **Registro no válido** | El número que acompaña a «registro» no tiene el formato del SJF. Suele ser una errata. |

También avisa cuando el texto llama *jurisprudencia* a una clave de tesis aislada (no lleva «J»)
o *tesis aislada* a una jurisprudencia, y cuando el año de la clave no es posible.

**Lo que todavía no hace:** comprobar que la tesis exista, que el rubro coincida o que siga
vigente. Eso requiere el acervo de tesis de la SCJN, que no tiene una vía abierta de descarga
masiva; mientras tanto, abre la ficha y léela antes de citarla. `--sin-tesis` apaga esta
revisión, y `--estricto` también sale con código 1 si hay registros no válidos.

## Cómo usarlo

**Web:** <https://beg-lag.github.io/verifica-citas/>

**Línea de comandos.** Necesitas [uv](https://docs.astral.sh/uv/). La primera vez descarga del
sitio el índice de cada ley citada a `~/.cache/verifica-citas`; después funciona sin conexión.

```bash
uvx --from git+https://github.com/BEG-lag/verifica-citas verifica-citas revisar escrito.docx --fecha 2025-06-01
```

<!-- salida:inicio -->
```console
$ verifica-citas revisar escrito.md --fecha 2025-06-01
escrito.md:1:23  OK     art. 14 · CPEUM
    Sin reforma posterior registrada. Está en el texto del 01-06-2025 (versión DOF 15-04-2025) y no se registra cambio hasta la versión más reciente (DOF 07-10-2026).
escrito.md:1:23  OK     art. 16 · CPEUM
    Sin reforma posterior registrada. Está en el texto del 01-06-2025 (versión DOF 15-04-2025) y no se registra cambio hasta la versión más reciente (DOF 07-10-2026).
escrito.md:1:71  OK     art. 17-A · CFF
    Sin reforma posterior registrada. Está en el texto del 01-06-2025 (versión DOF 29-12-2023) y no se registra cambio hasta la versión más reciente (DOF 09-04-2026).
escrito.md:1:176  DER    art. 15-A · LFT
    Aparece como derogado. El artículo 15-A de la LFT está derogado (dice «Se deroga») desde el DOF 23-04-2021.
escrito.md:3:23  REF    art. 123, apartado A, fr. IV · CPEUM
    Reformado después de la fecha. Estaba en el texto del 01-06-2025, pero la fracción IV cambió en la versión DOF 03-03-2026.
escrito.md:3:113  NOEX   art. 1011 · LFT
    No está en el texto consultado. La LFT no tiene artículo 1011 en ninguna versión del archivo.
escrito.md:3:181  NOEX   art. 14, fr. XI · LFDA
    No está en el texto consultado. El artículo 14 de la LFDA no tiene fracción XI el 01-06-2025 (tiene fracciones I a X).

escrito.md: 7 cita(s) al 01-06-2025. Sin reforma posterior registrada: 3, Aparece como derogado: 1, Reformado después de la fecha: 1, No está en el texto consultado: 2.
```
<!-- salida:fin -->

**Comentarios en Word.** Con `--anotar` escribe `escrito.verificado.docx` junto al original, con
un comentario de Word anclado exactamente en cada cita reformada, derogada, inexistente o no
verificable (estado, motivo, avisos y, si se reformó o derogó, el texto vigente), más un
comentario de resumen al inicio. El resto del documento queda intacto, byte por byte. Con
`--anotar-todas` comenta también las citas sin reforma registrada. El sitio hace lo mismo en tu navegador.

Otras opciones: `--ley LFT` resuelve «esta Ley» y las citas sin ley; `--formato json` o
`--formato markdown` para reportes; `--solo-problemas` oculta las citas válidas; `--texto`
imprime el texto del artículo; `--estricto` sale con código 1 si alguna cita está derogada,
reformada o no existe, para usarlo en CI sobre un repositorio de contratos o formatos. Con `-`
lee la entrada estándar.

El índice se administra con `verifica-citas datos descargar` (todo, unos 211 MB),
`verifica-citas datos construir --leyes-mx ../leyes-mx` (constrúyelo tú desde una copia o la URL
git de leyes-mx) y `verifica-citas datos estado`.

**Librería.**

```python
from verifica_citas import extraer, verificar
from verifica_citas.fuentes import abrir

datos = abrir()  # caché local; baja cada ley la primera vez que se cita
for cita in extraer("Conforme al artículo 15-A de la LFT y al 27 constitucional"):
    r = verificar(cita, datos, "2020-06-01")
    print(cita.describir(), cita.ley.slug, r.estado, r.motivo)
```

## Qué tan bien funciona

El conjunto de prueba es [`evaluacion/casos.json`](evaluacion/casos.json) (lo genera
[`generar_casos.py`](evaluacion/generar_casos.py), que documenta el método). Cada cita esperada
se anotó a mano y cada estado esperado se comprobó contra los archivos de leyes-mx con un script
independiente (`git show` y expresiones regulares, sin este código). Las citas reales salen de
las propias leyes; los conjuntos reservados se sacaron al azar de leyes-mx con una semilla fija.
El CI recalcula estas cifras en cada cambio y falla si esta tabla quedó vieja.

<!-- evaluacion:inicio -->
| Conjunto | Casos | Citas esperadas | Detectadas | Ley y estado correctos |
| --- | ---: | ---: | ---: | ---: |
| Reales: frases de leyes federales que citan otra ley | 34 | 57 | 57 (100.0%) | 57 (100.0%) |
| Redactados: estilo demanda, dictamen y contrato, con fechas | 34 | 57 | 55 (96.5%) | 55 (96.5%) |
| Reservados 1: frases al azar, usadas después para corregir fallas | 24 | 41 | 41 (100.0%) | 36 (87.8%) |
| Reservados 2: frases al azar, medidas a ciegas una vez | 20 | 27 | 21 (77.8%) | 20 (74.1%) |
| Reservados 3: frases al azar, medidas a ciegas una vez y usadas después para corregir fallas | 75 | 165 | 165 (100.0%) | 165 (100.0%) |
| Negativos: números y cláusulas, sin citas | 3 | 0 | 0 (n/a) | 0 (n/a) |

**Cuarta y quinta mediciones a ciegas (las cifras de referencia).** La cuarta: 150 frases al azar y 414 citas, con el protocolo publicado antes del sorteo ([`evaluacion/reservado4/PROTOCOLO.md`](evaluacion/reservado4/PROTOCOLO.md)) y medidas una sola vez. Las anotaron por separado dos agentes de IA que no vieron el código; son copias del mismo modelo, así que su acuerdo vale menos que el de dos personas.

- Las 36 leyes de siempre (cuarta): **180 de 190 detectadas (94.7%, IC 95% 90.6 a 97.1)**, **169 con ley y estado correctos (88.9%, IC 95% 83.7 a 92.7)**, precisión 97.3%.
- Las 282 leyes agregadas el 18-12-2026 (quinta, 150 frases nuevas anotadas por dos modelos distintos, [`evaluacion/reservado5/PROTOCOLO.md`](evaluacion/reservado5/PROTOCOLO.md)): **271 de 322 detectadas (84.2%, IC 95% 76.2 a 93.3)**, **257 con ley y estado correctos (79.8%, IC 95% 75.1 a 83.8)**, precisión 97.1%. 122 de 150 frases salieron sin ningún error. La versión anterior da 81.4% en las mismas frases.
- Las mismas 282 leyes en la cuarta: **162 de 224 detectadas (72.3%, IC 95% 66.1 a 77.8)**, **159 con ley y estado correctos (71.0%, IC 95% 64.7 a 76.5)**, precisión 97.6%. Una sola frase trae 100 de las 224 citas, y 43 de las 62 no detectadas son de su rango «40 a 84», corregido después.

**En total, 190 casos y 347 citas:** detección (recall) **97.7%**, precisión **98.5%**, ley y estado correctos en **96.0%** de las citas esperadas. De las 31 citas erróneas (derogadas, reformadas después de la fecha o inexistentes), **100.0%** se marcan con el estado correcto; falsas alarmas sobre citas correctas: **0.4%** (1 de 269).

**Medición a ciegas.** El segundo conjunto reservado se sacó al azar después del último cambio al extractor y se midió una sola vez sin tocar el código: 21 de 27 citas detectadas (77.8%) y 19 con ley y estado correctos (70.4%), con una falsa alarma (un apartado dentro de una fracción, CFF art. 28, fr. I, apartado B) que se corrigió después. La mayoría de las fallas son listas cuya ley sólo se nombra en un encabezado fuera de la frase.

**Tercera medición a ciegas.** 75 frases al azar y 165 citas, con el protocolo, la semilla y los commits congelados escritos antes de ver las frases ([`evaluacion/reservado3/PROTOCOLO.md`](evaluacion/reservado3/PROTOCOLO.md)), anotadas a mano antes de correr la herramienta y medidas una sola vez: **139 de 165 detectadas (84.2%, IC 95% 77.9 a 89.0)**, precisión 95.9%, y **130 con ley y estado correctos (78.8%, IC 95% 71.9 a 84.3)**. Después de medir aparecieron cinco errores de anotación: dos artículos del CPF que dicen «Derogado.» (la herramienta tenía razón) y tres de la LISR cuya reforma ya se publicó pero no está en vigor (la herramienta también se equivocaba); corregidos, 129 (78.2%). La cifra oficial es la medida. Fallas: listas separadas por punto y coma en decretos de reforma, rangos con letra («87-B a 87-Ñ»), «381 con las fracciones XI a XV», citas a «el presente Decreto» o a otra ley que sólo se nombra al final de la lista, y rótulos de artículos de decretos («ARTICULO 2o.-») tomados como citas. Se corrigieron después de medir; la fila de la tabla muestra el código actual y la cifra a ciegas queda como se midió.
<!-- evaluacion:fin -->

**Sexta medición a ciegas (22-12-2026), con estilo de escrito.** 160 fragmentos de demandas, amparos, contratos, escrituras y dictámenes, escritos sin ver el programa y sellados antes de correrlo ([`evaluacion/ciega-2026-12-22`](evaluacion/ciega-2026-12-22/README.md)): **216 de 222 citas detectadas (97.3%, IC 95% 94.2 a 98.8)** y **208 con el estado correcto (93.7%, IC 95% 89.7 a 96.2)**. Marcó las 24 citas erróneas (IC 95% 86.2 a 100) y no dio por falsa ninguna de las 189 vigentes. Incluye 45 citas a leyes de 21 estados. Los fragmentos los redactó un modelo de IA, no son escritos reales, y no se comparan con las mediciones anteriores, que usan frases de leyes.

Detalle y método en la [página de exactitud](https://beg-lag.github.io/verifica-citas/exactitud.html).

## Remisiones rotas en la ley federal

Al correr el linter sobre cada artículo de las 36 leyes que se han revisado a mano aparece esto
([Markdown](informes/remisiones-rotas.md), [JSON](docs/data/remisiones.json)):

<!-- remisiones:inicio -->
**[18 artículos vigentes, en 8 leyes](https://beg-lag.github.io/verifica-citas/remisiones.html)** citan, con el nombre de la ley, un artículo, fracción o inciso que hoy está derogado o no existe (20 remisiones). Otras 4 se rompen cuando entren en vigor reformas ya publicadas.
<!-- remisiones:fin -->

Por ejemplo, el artículo 23 del *Código Civil Federal* remite, desde el 27-03-2020, al 435, derogado
el 03-06-2019; y el 1004-B de la *Ley Federal del Trabajo* multa por incumplir el 15-B, derogado en
2021. El 18-12-2026 se leyó cada una contra el texto vigente de la Cámara de Diputados. Las citas
cuya ley sólo se sobrentiende quedan fuera para no dar falsos positivos. El reporte dice qué remite
a qué y qué dice hoy el destino; qué alcance tiene esa remisión es cuestión de interpretación que
esta herramienta no responde.
`scripts/remisiones_rotas.py` lo regenera y el flujo semanal lo mantiene al día.

El mismo conjunto corre contra la versión del navegador, que debe devolver exactamente las
mismas citas, estados, posiciones y mensajes que Python en cada caso; en desarrollo también
coincidió en 20,390 citas extraídas de nueve códigos completos.

## Cómo funciona

```mermaid
flowchart LR
    T["Tu texto<br/>.docx · .md · .txt · pegado"] --> X["Extractor<br/>expresiones regulares sobre una copia doblada<br/>(minúsculas, sin acentos, misma longitud)"]
    N["Nombres y abreviaturas<br/>322 leyes y 138 reglamentos<br/>+ 35 conocidos fuera del archivo"] --> X
    X --> C["Citas<br/>ley · artículo · apartado · fracción · inciso"]
    L[("leyes-mx<br/>un commit por reforma,<br/>fechado en su publicación en el DOF")] -->|"indice.py: cada versión,<br/>dividida en artículos"| I["Índice por ley (JSON)<br/>versiones · tramos de cada artículo · textos distintos"]
    C --> V{"Verificador<br/>versión aplicable en la fecha<br/>contra la versión más reciente"}
    I --> V
    V --> R["Estado · motivo · avisos<br/>texto en la fecha y texto vigente"]
```

- **Índice.** `indice.py` recorre los commits de cada `leyes/<slug>.md` de leyes-mx (cada uno
  fechado en la publicación en el DOF de la reforma que refleja), divide cada versión en
  artículos con las mismas convenciones de encabezados que
  [mcp-leyes](https://github.com/BEG-lag/mcp-leyes) y guarda, por artículo, los tramos de
  versiones en que tuvo cada texto. 322 leyes y 138 reglamentos, 1,933 versiones, unos 95 MB de JSON, un archivo por
  ordenamiento, más los 349 estatales.
- **Extractor.** Busca sobre una copia *doblada* del texto (minúsculas, sin acentos, misma
  longitud) para que las posiciones correspondan al original; las abreviaturas se comparan
  sobre el original porque ahí importan las mayúsculas (`LFT`, `CCom`, `LGAg`). Maneja listas y
  rangos (`artículos 1o. a 5o.`, `fracciones I a X`), sufijos (`3o. Bis`, `139 Quáter`,
  `1390 bis 49`), detalles antes o después del artículo (`fracción VIII del art. 14`,
  `artículo 123, apartado A, fracción IV`), `constitucional(es)`, listas con la ley al final y
  referencias hacia atrás (`del mismo ordenamiento`, `del citado Código`, que buscan la última
  ley de ese tipo mencionada en el texto). Omite artículos transitorios y referencias a
  contratos o estatutos.
- **Unas reglas, dos entornos.** Las expresiones regulares viven en Python; la construcción las
  escribe en [`docs/data/patrones.json`](docs/data/patrones.json) y el navegador compila
  exactamente esas. Una prueba falla si el archivo publicado se aparta del código.
- **Verificador.** Toma la última versión archivada en o antes de tu fecha, recorta el artículo
  al apartado, fracción e inciso citados y compara esa unidad (sin las notas editoriales de la
  Cámara) con cada versión posterior.

## Límites

- **La cobertura es la de leyes-mx:** 322 leyes y códigos federales, y 138 reglamentos de esas leyes. 245 leyes tienen historial, donde el
  Internet Archive guardó copias; del resto hay únicamente el texto vigente. También tiene 349 códigos y
  leyes de los 32 estados: 157 con el texto que publica su congreso y 192 con el que consolida la
  Suprema Corte, de 9 a 13 por estado y sólo el más reciente. No incluye las demás leyes estatales, NOM ni reglamentos interiores: esas citas salen como *fuera del archivo*. Si una ley local se llama igual que una federal y la cita no dice el estado, se lee como la federal.
- Las invalideces que declara la Suprema Corte se avisan sólo si el propio texto las anota.
- Las tesis se
  reconocen y se enlazan al SJF, pero no se verifica su contenido (ver *Tesis del SJF*).
- **Las fechas son de publicación en el DOF.** Si un decreto difiere su entrada en vigor a una fecha
  fija («el 1 de enero de 2027»), hasta ese día se verifica contra el texto anterior. Los plazos en
  días y las excepciones de los transitorios no se calculan, salvo los que contamos a mano: el resultado lo dice. Entre dos versiones archivadas puede haber reformas sin copia
  propia; la herramienta lo avisa.
- **Los párrafos no se verifican por separado**; las fracciones, incisos y apartados sí.
- **Los comentarios de Word** se anclan en el cuerpo del documento; las citas en notas al pie se
  listan en el comentario de resumen.
- **Es un linter, no un lector.** Encuentra las formas de cita que conoce. Una lista cuya ley sólo
  se nombra en un encabezado fuera de la frase saldrá como *ley no identificada* o, con ley por
  omisión, atribuida a la ley equivocada.
- La frescura depende de leyes-mx. Un flujo semanal reconstruye el índice; la fecha de la última
  construcción aparece al pie del sitio.

## Privacidad

El sitio no tiene servidor propio. Tu texto se procesa en la pestaña de tu navegador; las únicas
peticiones son a los archivos públicos del índice en `data/` del mismo sitio, y la política de
seguridad de la página (`connect-src 'self'`) bloquea conexiones a cualquier otro origen. Sin
analítica, sin fuentes ni scripts de terceros. El CLI y la librería sólo descargan el índice
público.

## Aviso

No oficial. No constituye opinión legal ni asesoría fiscal. Sólo el *Diario Oficial de la
Federación* es fuente auténtica. Este proyecto no está afiliado a la Cámara de Diputados, al DOF
ni al Internet Archive. Verifica cualquier conclusión jurídica contra la publicación oficial y
con la autoridad competente.

## Autor

Hecho por **Benjamín Esponda García**, abogado corporativo mexicano (energía, hidrocarburos y
minería) que construye con IA. Más en [pivotek.mx](https://pivotek.mx). Proyectos hermanos:
[leyes-mx](https://github.com/BEG-lag/leyes-mx), la ley como código que lee esta herramienta, y
[mcp-leyes](https://github.com/BEG-lag/mcp-leyes), la ley federal en cualquier fecha para agentes
de IA.

Código bajo [licencia MIT](LICENSE). Los textos de las leyes vienen de leyes-mx; consulta su
[DATA-LICENSE](https://github.com/BEG-lag/leyes-mx/blob/main/DATA-LICENSE.md).
