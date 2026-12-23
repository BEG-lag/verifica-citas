// Corre el conjunto de prueba con la implementación del navegador (docs/verifica.js)
// y compara cita por cita con la de Python (tests/js/python.json, que genera pytest).
// Uso: node tests/js/evaluar.mjs [--escribir resultado.json]
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { configurar, crearCatalogo, extraer, verificar } from "../../docs/verifica.js";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const datosDir = join(raiz, "docs", "data");
const leer = (p) => JSON.parse(readFileSync(p, "utf-8"));
configurar(leer(join(datosDir, "patrones.json")));
const cat = crearCatalogo(leer(join(datosDir, "nombres.json")));
const cache = new Map();
const datos = {
  ley(slug) {
    const ruta = join(datosDir, "leyes", `${slug}.json`);
    if (!cache.has(slug)) cache.set(slug, existsSync(ruta) ? leer(ruta) : null);
    return cache.get(slug);
  },
};

const casos = [...leer(join(raiz, "evaluacion", "casos.json")).casos, ...["estatales", "recientes"].flatMap((f) => leer(join(raiz, "tests", "fixtures", `${f}.json`)))];
const salida = {};
for (const caso of casos) {
  const citas = extraer(caso.texto, cat, { leyPorOmision: caso.ley_por_omision ?? null });
  salida[caso.id] = citas.map((c) => {
    const r = verificar(c, datos, caso.fecha);
    return { ley: c.ley.ley ? c.ley.ley.slug : null, articulo: c.articulo, fraccion: c.fraccion, estado: r.estado, inicio: c.inicio, fin: c.fin, motivo: r.motivo, avisos: r.avisos, rotulo: r.rotulo ?? null, comentar: Boolean(r.comentar), enlace: r.enlace };
  });
}
const i = process.argv.indexOf("--escribir");
if (i > 0) writeFileSync(process.argv[i + 1], JSON.stringify(salida, null, 1));
else console.log(JSON.stringify(salida));
