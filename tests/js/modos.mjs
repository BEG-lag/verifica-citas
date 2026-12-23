// Cada verificador revisa lo suyo y manda al otro lo que no le toca; lo usa
// tests/test_paridad_js.py. Uso: node tests/js/modos.mjs < texto ; escribe JSON.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { configurar, crearCatalogo, extraer, leToca, paraElOtro, rotuloDe, verificar } from "../../docs/verifica.js";

const datosDir = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "docs", "data");
const leer = (p) => JSON.parse(readFileSync(p, "utf-8"));
configurar(leer(join(datosDir, "patrones.json")));
const cat = crearCatalogo(leer(join(datosDir, "nombres.json")));
const citas = extraer(readFileSync(0, "utf-8"), cat);
const salida = {};
for (const modo of ["federal", "estatal"]) {
  const cargadas = [];
  const datos = { ley: (s) => { cargadas.push(s); return leer(join(datosDir, "leyes", `${s}.json`)); } };
  const rs = citas.map((c) => (leToca(c, modo) ? verificar(c, datos, "2026-12-22") : paraElOtro(c, modo, "2026-12-22")));
  salida[modo] = { resultados: rs.map((r) => [r.cita.articulo, r.estado, rotuloDe(r), r.motivo]), cargadas };
}
console.log(JSON.stringify(salida));
