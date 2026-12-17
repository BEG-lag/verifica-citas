# Tercera muestra reservada (reservado3): protocolo fijado antes de ver las frases

Escrito el 17-12-2026, antes de sacar la muestra. Este archivo y los scripts
`muestra_ciega.py` y `comprobar_estados.py` se guardan en git **antes** de correr el
muestreo, para que se pueda comprobar que el método no se ajustó a las frases.

## Objetivo

Medir, a ciegas y una sola vez, qué tan bien detecta verifica-citas las citas a
artículos en texto que su código nunca vio, con una muestra más grande que la de
`reservado2` (27 citas). Meta: unas 100 citas esperadas.

## Versiones congeladas

| Pieza | Versión |
| --- | --- |
| verifica-citas (código que se mide) | commit `89ccf290e9b2d410cf058fd8036fced4416335ec` |
| leyes-mx (universo de frases y estados) | commit `f85ed2dfbdea6b7f34d8e930aa55f97f36e6efab`, el mismo con el que se construyó `docs/data` |
| Semilla | `20261217` |
| Tamaño | 75 frases |

Ningún archivo de `src/` ni de `docs/*.js` cambia entre este protocolo y la medición.

## Universo y frases

1. Los 36 archivos `leyes/<slug>.md` de leyes-mx en el commit fijado (sin los
   `*.reformas.md`), leídos con `git show`. Se omite el encabezado YAML.
2. Se descartan líneas vacías, encabezados (`#`) y notas en cursivas (`*...*`).
3. Cada línea se parte en oraciones donde aparece `. ` seguido de mayúscula.
4. Se conservan las oraciones de 40 a 700 caracteres.

## Filtro de candidatas (independiente del extractor)

Una oración es candidata si su texto en minúsculas y sin acentos contiene:

- `articulo`, `articulos`, `art.`, `arts.`, `precepto`, `preceptos`, `numeral` o
  `numerales`, seguido de un dígito a no más de 3 caracteres; o
- un número seguido de `constitucional` o `constitucionales`.

El filtro no usa código de verifica-citas. **Sesgo declarado:** la muestra sólo
contiene citas con una palabra ancla explícita junto al número. Las citas que el
filtro no ve (por ejemplo, «el 27 de la Constitución» sin la palabra artículo) no
entran, así que la detección medida puede ser algo mayor que en texto libre.

Se excluyen las oraciones que ya están, con el mismo texto, en `evaluacion/casos.json`.

## Muestreo

Las candidatas se ordenan por (slug, posición en el archivo) y se toman 75 con
`random.Random(20261217).sample`. La salida es `muestra.json` (id, ley, texto).

## Anotación (a mano, antes de correr verifica-citas)

Reglas, iguales a las de `reservado` y `reservado2`:

- Se anota toda cita que identifique un artículo **por su número**, incluidas las de
  la propia ley («artículo 17 de esta Ley»). Las referencias sin número («el artículo
  anterior», «este artículo») no se anotan.
- Una entrada por fracción citada; sin fracción, `fraccion` va vacía. Apartados,
  incisos y párrafos no generan entradas propias.
- Ley: el slug de leyes-mx si la ley está en el corpus. Si es otra ley fuera del
  corpus (o un decreto, reglamento o ley local), ley vacía y estado `no_cubierta`.
  Si sin contexto fuera de la frase no se puede saber de qué ley es, ley vacía y
  estado `sin_ley`.
- Ley por omisión: la de la frase, como haría quien revisa esa ley.
- Fecha del caso: vacía (hoy). Estado esperado según leyes-mx en el commit fijado:
  `vigente`, `derogado`, `no_existe`, `no_cubierta` o `sin_ley`.
- Etiquetas como en el resto del conjunto: `17-a`, `115-bis`, `1` para «1o.».

## Comprobación independiente de los estados

`comprobar_estados.py` lee el archivo de leyes-mx en el commit fijado con `git show`,
localiza el encabezado del artículo y la fracción con expresiones regulares propias
(no importa nada de verifica-citas) y dice si existe, si está derogado o si no
existe. Si su resultado no coincide con la anotación, se relee el texto de la ley a
mano. **Nunca se corre verifica-citas para decidir una anotación.**

## Congelación y medición

1. Las anotaciones se guardan en git (`generar_casos.py`, categoría `reservado3`)
   antes de medir.
2. Se corre una sola vez `verifica-citas evaluar` y el resultado de la categoría se
   guarda en `evaluacion/medicion_ciega_reservado3.json`, con fecha y commits.
3. Se publica lo que salga, sea mejor o peor que el 77.8 % de `reservado2`.
4. Se reporta detección y «ley y estado correctos» con intervalo de confianza de
   Wilson al 95 %.
5. Los fallos se listan para corregirlos **después**; desde ese momento la muestra
   cuenta como usada, igual que `reservado`.

## Fuera de alcance

Las leyes no citan tesis, así que esta muestra no mide la detección de tesis. Esa
cifra sigue siendo la de `evaluacion/tesis.json`, escrita por el autor y no a ciegas.

## Precisiones de anotación (escritas al anotar, antes de medir)

Al leer las 75 frases aparecieron casos que las reglas de arriba no resolvían del
todo. Se decidieron así, antes de correr verifica-citas:

1. **Citas repetidas.** Si una frase cita dos veces el mismo artículo y fracción de
   la misma ley, se anota una sola vez.
2. **Rangos.** Los rangos se expanden, también los de letra: «87-B a 87-Ñ» son 14
   artículos; «382 a 399» son 18.
3. **Rótulos de decretos.** «ARTICULO 2o.-» o «ARTÍCULO TERCERO.» al inicio de un
   artículo de un decreto es su rótulo, no una cita.
4. **«Esta Ley» en transitorios de otros decretos.** Dos frases del archivo del CPF
   (res3-07 y res3-69) son transitorios del decreto de la Ley General en Materia de
   Desaparición: en rigor «esta Ley» es esa ley. Por la regla de ley por omisión se
   anotan como CPF, con nota. Favorece un poco a la herramienta.
5. **Nombres anteriores.** «Código Penal para el Distrito Federal en Materia de Fuero
   Común, y para toda la República en Materia de Fuero Federal» es el CPF y «Código
   Civil para el Distrito Federal en Materia Común y para toda la República en Materia
   Federal» es el CCF; se anotan con su slug.
6. **Errata del corpus.** En la LFT, la fracción IV del artículo 539 está escrita
   «lV.» (L minúscula). La fracción existe y se anota vigente; el comprobador la marca
   como inexistente y es la única discrepancia que queda.
7. **Error del comprobador corregido.** La primera versión de `comprobar_estados.py`
   borraba los dígitos de las claves («167 Bis 1» quedaba como «167-bis») y la tilde
   de la ñ. Se corrigió antes de fijar los estados.

Resultado de la anotación: 75 frases, 165 citas esperadas (139 con ley del corpus).
