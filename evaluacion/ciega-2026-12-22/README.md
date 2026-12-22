# Medición a ciegas del 22-12-2026

160 fragmentos escritos sin ver el programa, sus pruebas ni sus casos, y sellados antes de correrlo. Versión medida: `5abc23f`.

| Medida | Resultado | IC 95 % |
|:--|:--|:--|
| Detección | 216 de 222 (97.3 %) | 94.2 a 98.8 |
| Ley correcta | 210 de 222 (94.6 %) | 90.8 a 96.9 |
| Estado correcto | 208 de 222 (93.7 %) | 89.7 a 96.2 |
| Citas erróneas marcadas | 24 de 24 | 86.2 a 100 |
| Vigentes dadas por falsas | 0 de 189 | 0 a 2.0 |

- Antes de corregir dos respuestas esperadas (LISR 27 y 28), el estado correcto era 206 de 222 (92.8 %).
- `casos.json` (sellado): sha256 `013a04ec33d48fa996b8cf62fd31a097ffd703e57c69c40e81e19b4b38bea622`.
- Los fragmentos los escribió un modelo de IA; no son escritos reales.
- Las fallas encontradas se corrigieron después, así que este conjunto ya no es ciego: un número nuevo necesita casos nuevos.
