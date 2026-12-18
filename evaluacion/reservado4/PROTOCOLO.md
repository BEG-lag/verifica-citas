# Cuarta muestra reservada (reservado4): protocolo fijado antes de ver las frases

Escrito el 18-12-2026, antes de sacar la muestra. Este archivo y los scripts
`muestra_ciega.py`, `comprobar_estados.py` y `medir.py` se guardan en git **antes** de
correr el muestreo, para que se pueda comprobar que el método no se ajustó a las frases.

Sigue el protocolo de `reservado3`. Aquí sólo se escribe lo que cambia y lo que hace
falta para leerlo solo.

## Objetivo

1. Saber si las correcciones hechas después de la tercera medición (84.2 % de detección,
   78.8 % con ley y estado) sirven en frases que nadie había visto.
2. Medir por primera vez las leyes que se agregaron el 18-12-2026, cuando leyes-mx pasó
   de 36 a 318.

## Versiones congeladas

| Pieza | Versión |
| --- | --- |
| verifica-citas «antes» | commit `2643fcf6` (último con 36 leyes), con su propio `docs/data` |
| verifica-citas «actual» | commit `d4d24da81452b385f02c0b364bd64ddd6edb8470`, con su propio `docs/data` (318 leyes) |
| leyes-mx (universo y estados) | commit `f3172421c5d81c1a797a5754640a03912ac3c2b0` |
| Semilla | `20261218` |

Ningún archivo de `src/` ni de `docs/*.js` cambia entre este protocolo y la medición.

## Dos grupos

- **A, las 36 leyes de siempre:** 75 frases. Es la cifra comparable con `reservado3`. Se
  mide con las dos versiones.
- **B, las 282 leyes nuevas:** 75 frases. Se mide sólo con la versión actual.

Se reportan por separado. No se promedian: el grupo A es la serie histórica.

## Universo, filtro y sorteo

Iguales a `reservado3`: oraciones de 40 a 700 caracteres, sin encabezados ni notas; es
candidata la que tiene una palabra ancla junto a un número, con un filtro que no usa
código de verifica-citas; se excluyen las que ya están en `casos.json`. Para cada grupo,
las candidatas se ordenan por (slug, posición) y se sortean con `random.Random(semilla)`,
primero A y después B. Mismo sesgo declarado: sólo entran citas con ancla explícita.

## Anotación

**Cambio respecto de `reservado3`:** quien modificó el extractor no anota. Anotan dos
agentes por separado, que reciben sólo las frases, las reglas y los textos de leyes-mx;
no ven el código, ni los resultados, ni las anotaciones del otro. Los desacuerdos se
resuelven leyendo la frase y la ley, y quedan listados en `desacuerdos.json` **antes** de
medir. Nunca se corre verifica-citas para decidir una anotación.

Reglas:

1. Se anota toda cita que identifique un artículo por su número, incluidas las de la
   propia ley. No se anotan referencias sin número («el artículo anterior»).
2. Una entrada por fracción citada; sin fracción, vacía. Apartados, incisos y párrafos no
   generan entradas propias.
3. Ley: el slug de leyes-mx. Si es otra ley, decreto, reglamento o norma que no está en
   el corpus, ley vacía y `no_cubierta`. Si no se puede saber de qué ley es, ley vacía y
   `sin_ley`.
4. Ley por omisión: la del archivo del que sale la frase, también en sus transitorios.
5. Las citas repetidas dentro de una frase se anotan una vez.
6. Los rangos se expanden, también los de letra.
7. El rótulo de un artículo («ARTÍCULO 2o.-» al inicio) no es una cita.
8. Los nombres anteriores de una ley del corpus se anotan con su slug.
9. Etiquetas: `17-a`, `115-bis`, `58-1`, `1` para «1o.».

## Estados

Los pone `comprobar_estados.py`, con expresiones regulares propias, sobre leyes-mx en el
commit fijado: `vigente`, `derogado` o `no_existe`. Si la ley está en el corpus y el
resultado es `no_existe` o `derogado`, se relee el texto a mano. Si el artículo fue
cambiado por un decreto publicado que todavía no entra en vigor y leyes-mx conserva la
versión anterior, lo correcto es `reformado`.

Para la versión «antes» no hay ajuste: el grupo A sólo tiene leyes que ya cubría, y una
cita a una ley nueva se anota para ella como `no_cubierta`.

## Medición

1. Las anotaciones se guardan en git antes de medir.
2. `medir.py` se corre una sola vez por versión y guarda `medicion.json`.
3. Se publica lo que salga.
4. Detección, precisión, y ley y estado correctos, con intervalo de Wilson al 95 %.
5. Los fallos se listan para corregirlos después. Desde ese momento la muestra cuenta
   como usada.

## Precisiones (escritas al anotar, antes de medir)

1. **Acuerdo.** Los dos anotadores coincidieron en las 414 citas. Son copias del mismo
   modelo: pueden compartir un error, así que este acuerdo vale menos que el de dos
   personas. Se releyeron 32 frases al azar (semilla 99), sin cambios.
2. **Sufijos.** Se escriben como en `casos.json`: sin acento y con una sola forma para los
   sinónimos («Quintus» y «Quinquies»). El comprobador usa la misma tabla.
3. **«83 Quat».** Una frase de la Ley Federal de Armas de Fuego abrevia así «83 Quáter»;
   se anota `83-quater`.
4. **Transitorios de otros decretos.** Por la regla de ley por omisión, cinco citas quedan
   con una ley que no es la suya (res4a-47, res4b-28 y res4b-36 hablan de otras leyes).
   Igual que en `reservado3`, favorece un poco a la herramienta.
5. **Reformas que aún no rigen.** Se buscaron en las leyes citadas los decretos con entrada
   en vigor el 01-01-2027: LISR 22, 25 y 78 se anotan `reformado`. La fracción II del 25 no
   cambió y queda `vigente`.

Resultado de la anotación: 150 frases, 414 citas (190 en el grupo A y 224 en el B).
