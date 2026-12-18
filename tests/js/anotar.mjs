// Anota un .docx con la implementación del navegador; lo usa tests/test_docx.py
// para comparar con Python. Uso: node tests/js/anotar.mjs entrada.docx salida.docx FECHA_ISO DIA
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { configurar, crearCatalogo, extraer, extraerTesis, verificar } from "../../docs/verifica.js";
import { anotarArchivos, escribirZip, leerDocx, notasDeResultados } from "../../docs/docx.js";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const datosDir = join(raiz, "docs", "data");
const leer = (p) => JSON.parse(readFileSync(p, "utf-8"));
configurar(leer(join(datosDir, "patrones.json")));
const cat = crearCatalogo(leer(join(datosDir, "nombres.json")));
const catalogo = leer(join(datosDir, "catalogo.json"));
const enIndice = new Set(catalogo.leyes.map((l) => l.slug));
const datos = { ley: (s) => (enIndice.has(s) ? leer(join(datosDir, "leyes", `${s}.json`)) : null) };
const [entrada, salida, fechaIso, dia] = process.argv.slice(2);
const bytes = readFileSync(entrada);
const d = await leerDocx({ arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) });
const resultados = extraer(d.texto, cat).map((c) => verificar(c, datos, dia));
const abrev = Object.fromEntries(catalogo.leyes.map((l) => [l.slug, l.abreviatura]));
const { notas } = notasDeResultados(resultados, abrev, d.largoCuerpo, { tesis: extraerTesis(d.texto) });
const { archivos } = anotarArchivos(d.zip, notas, fechaIso);
writeFileSync(salida, Buffer.from(await (await escribirZip(archivos)).arrayBuffer()));
