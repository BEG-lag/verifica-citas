Tarea: anotar citas a artículos de ley en 150 frases de leyes mexicanas.

Lee `frases.json` (id, ley = slug del archivo de donde sale la frase, texto) y `leyes.tsv` (slug <tab> título de las 318 leyes del corpus). Escribe `anotacion.json`: un objeto {id: [citas]}, con TODAS las ids, aunque la lista quede vacía. Cada cita: {"ley": slug o null, "articulo": "17-a", "fraccion": "VIII" o null, "estado": null, "no_cubierta" o "sin_ley"}.

Reglas:
1. Anota toda cita que identifique un artículo POR SU NÚMERO, incluidas las de la propia ley («artículo 17 de esta Ley»). No anotes referencias sin número («el artículo anterior», «este artículo»).
2. Una entrada por cada fracción citada del artículo («artículo 5, fracciones I y III» son dos entradas). Sin fracción, fraccion = null. Los apartados, incisos y párrafos no generan entradas propias ni se registran.
3. ley = slug de leyes.tsv, y estado = null. Si la cita es a otra ley, decreto, reglamento, tratado, ley local o norma que NO está en leyes.tsv: ley = null y estado = "no_cubierta". Si con la frase no se puede saber de qué ley es: ley = null y estado = "sin_ley".
4. Ley por omisión: si la frase no nombra la ley («el artículo 12», «esta Ley», «este Código», «el presente ordenamiento»), es la del campo `ley`, también cuando la frase viene de un transitorio.
5. Si una frase cita dos veces lo mismo (misma ley, artículo y fracción), anótalo una vez.
6. Los rangos se expanden completos: «artículos 10 a 13» son cuatro entradas; «87-B a 87-E» son cuatro; «fracciones I a IV» son cuatro.
7. El rótulo de un artículo al inicio de la frase («ARTÍCULO 2o.-», «**Artículo 3.**») NO es una cita. Los transitorios con número ordinal en letra («artículo Tercero transitorio») tampoco.
8. Los nombres anteriores de una ley del corpus se anotan con su slug actual (el Código Civil o Penal «para el Distrito Federal en materia común y para toda la República en materia federal» son ccf y cpf). «Constitución» o «constitucional» es cpeum.
9. Etiqueta del artículo en minúsculas con guiones: «17-A» = "17-a"; «115 Bis» = "115-bis"; «1o.» = "1"; «58-1» = "58-1"; «29-A Bis» = "29-a-bis"; «270 Bis 1» = "270-bis-1"; «353-Ñ» = "353-ñ". Fracciones en romanos mayúsculas; si lleva Bis: "XII Bis".
10. Números que no son artículos de ley (cláusulas, anexos, páginas, oficios, «numeral 3» de un mismo artículo, artículos de las disposiciones transitorias de un decreto) no se anotan. «Numeral 14 constitucional» sí es un artículo.

Trabaja leyendo cada frase. No uses expresiones regulares ni programas para extraer las citas: sólo puedes usar un programa para escribir el JSON y validar que estén las 150 ids y el formato. No abras ninguna carpeta llamada verifica-citas ni nada fuera de tu carpeta, salvo `~/GitHub/leyes-mx/leyes/<slug>.md` si necesitas contexto para saber de qué ley habla una frase.

Al terminar, responde sólo con: total de citas, cuántas no_cubierta y sin_ley, y la lista de ids en que dudaste con una línea de motivo cada una.
