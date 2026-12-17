// Corre evaluacion/tesis.json con la implementación del navegador; lo usa
// tests/test_tesis.py para comparar con Python. Uso: node tests/js/tesis.mjs salida.json
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { configurar, extraerTesis } from "../../docs/verifica.js";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const leer = (p) => JSON.parse(readFileSync(p, "utf-8"));
configurar(leer(join(raiz, "docs", "data", "patrones.json")));
const salida = {};
for (const caso of leer(join(raiz, "evaluacion", "tesis.json")).casos) {
  salida[caso.id] = extraerTesis(caso.texto).map((t) => ({
    clave: t.clave, organo: t.organo, tipo: t.tipo, epoca: t.epoca, anio: t.anio, registro: t.registro,
    estado: t.estado, motivo: t.motivo, avisos: t.avisos, url: t.url, inicio: t.inicio, fin: t.fin,
  }));
}
writeFileSync(process.argv[2], JSON.stringify(salida, null, 1));
