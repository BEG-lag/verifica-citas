# Quinta muestra reservada (reservado5): protocolo fijado antes de ver las frases

Escrito el 18-12-2026, antes de sacar la muestra. Este archivo, `REGLAS.md` y los scripts
se guardan en git **antes** del sorteo. Sigue a `reservado4`; aquí va lo que cambia.

## Objetivo

Saber si la detección en las 282 leyes agregadas el 18-12-2026, que en la cuarta medición
fue de 72.3 %, sube con los arreglos hechos después (rangos largos, fracciones escritas
antes del artículo y listas que se cortaban). Se publica lo que salga.

## Versiones congeladas

| Pieza | Versión |
| --- | --- |
| verifica-citas «actual» | commit `df012021a130ca80d75e4d453d65cd34e84e1a21`, con su `docs/data` |
| verifica-citas «anterior» | commit `d4d24da81452b385f02c0b364bd64ddd6edb8470`, el que dio 72.3 %, con su `docs/data` |
| leyes-mx | commit `f3172421c5d81c1a797a5754640a03912ac3c2b0` |
| Semilla | `2026121805` |

La versión «anterior» se mide en las mismas frases para separar la mejora del sorteo.
Ningún archivo de `src/` ni de `docs/*.js`
cambia entre este protocolo y la medición.

## Universo

150 frases de las 282 leyes nuevas, con el mismo filtro de `reservado4`. Para corregir se
miraron frases de leyes-mx, así que el universo se partió antes en dos por la huella sha256
de cada frase: las de primer byte par se usaron para corregir y **sólo las impares entran al
sorteo**. También se excluyen las de `casos.json` y `reservado4`. Límite: dos frases casi
iguales pueden quedar en mitades distintas.

## Anotación

Dos agentes de IA de **modelos distintos** (Opus y Sonnet) anotan por separado con
`REGLAS.md`, sin ver el código, los resultados ni el trabajo del otro. Los desacuerdos se
resuelven leyendo la frase y la ley, y se listan en `desacuerdos.json` antes de medir. Nunca
se corre verifica-citas para decidir una anotación. Los estados los pone
`comprobar_estados.py`; los derogados e inexistentes se releen.

## Cifras

1. Anotaciones en git antes de medir; una sola medición por versión.
2. Detección, ley y estado correctos, y precisión, como en `reservado4`.
3. **Frases sin ningún error**, para que una frase con cien citas no decida el resultado.
4. Además del intervalo de Wilson, uno que remuestrea frases completas: es el que vale
   cuando varias citas vienen de la misma frase.

## Precisiones (escritas al anotar, antes de medir)

1. **Acuerdo.** Opus y Sonnet coincidieron en las 322 citas. Son modelos distintos, pero de
   la misma empresa: pueden compartir errores, y no equivale al acuerdo de dos personas.
   Se releyeron 24 frases, sin cambios.
2. **Nombres de leyes y decretos.** Los artículos que aparecen dentro del nombre de una ley
   («Reglamentaria de la fracción XXI del artículo 73…») se anotan como cita.
3. **«La Ley Reglamentaria»** en sentencias de acción de inconstitucionalidad es
   `lrfiyii_art105`; «el citado artículo 302» de res5-094 es de la Ley del Seguro Social,
   por el párrafo anterior del archivo.
4. **Sufijos** sin acento, como en `reservado4`.
5. **Reformas que aún no rigen.** Aduanera, Derechos, LISR y LFT tienen disposiciones que
   entran en vigor el 01-01-2027; ninguna toca los artículos citados.

Resultado: 150 frases, 322 citas; 145 frases tienen al menos una. La frase más larga trae 49.
