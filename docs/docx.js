// .docx en el navegador, sin bibliotecas: lectura con posiciones y anotación con
// comentarios de Word. Es un port de src/verifica_citas/docx.py; las pruebas
// comparan el XML que producen ambos.
//
// Un .docx es un ZIP. Se descomprime con DecompressionStream("deflate-raw") y se
// vuelve a comprimir con CompressionStream("deflate-raw"), que traen los
// navegadores actuales y Node 18+.

import { ESTADOS_TESIS, describir, describirTesis, dof, rotuloDe } from "./verifica.js";

// ------------------------------------------------------------------ ZIP

async function flujo(bytes, transformacion) {
  const s = new Blob([bytes]).stream().pipeThrough(transformacion);
  return new Uint8Array(await new Response(s).arrayBuffer());
}
const inflar = (b) => flujo(b, new DecompressionStream("deflate-raw"));
const desinflar = (b) => flujo(b, new CompressionStream("deflate-raw"));

const TABLA_CRC = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();
function crc32(bytes) {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) c = TABLA_CRC[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

export async function leerZip(buf) {
  const vista = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  let fin = -1;
  for (let i = buf.length - 22; i >= Math.max(0, buf.length - 65557); i--) {
    if (vista.getUint32(i, true) === 0x06054b50) { fin = i; break; }
  }
  if (fin < 0) throw new Error("El archivo no parece un .docx (ZIP) válido.");
  const total = vista.getUint16(fin + 10, true);
  let pos = vista.getUint32(fin + 16, true);
  const dec = new TextDecoder();
  const salida = new Map(); // nombre -> bytes sin comprimir, en el orden del archivo
  for (let n = 0; n < total; n++) {
    if (vista.getUint32(pos, true) !== 0x02014b50) break;
    const metodo = vista.getUint16(pos + 10, true);
    const comprimido = vista.getUint32(pos + 20, true);
    const largoNombre = vista.getUint16(pos + 28, true);
    const largoExtra = vista.getUint16(pos + 30, true);
    const largoComentario = vista.getUint16(pos + 32, true);
    const local = vista.getUint32(pos + 42, true);
    const nombre = dec.decode(buf.subarray(pos + 46, pos + 46 + largoNombre));
    const ini = local + 30 + vista.getUint16(local + 26, true) + vista.getUint16(local + 28, true);
    const datos = buf.subarray(ini, ini + comprimido);
    salida.set(nombre, metodo === 0 ? datos : await inflar(datos));
    pos += 46 + largoNombre + largoExtra + largoComentario;
  }
  return salida;
}

export async function escribirZip(archivos) {
  const enc = new TextEncoder();
  const partes = [];
  const central = [];
  let offset = 0;
  for (const [nombre, datos] of archivos) {
    const n = enc.encode(nombre);
    const comp = await desinflar(datos);
    const crc = crc32(datos);
    const local = new DataView(new ArrayBuffer(30));
    local.setUint32(0, 0x04034b50, true);
    local.setUint16(4, 20, true);
    local.setUint16(6, 0x0800, true); // nombres en UTF-8
    local.setUint16(8, 8, true);
    local.setUint32(14, crc, true);
    local.setUint32(18, comp.length, true);
    local.setUint32(22, datos.length, true);
    local.setUint16(26, n.length, true);
    partes.push(new Uint8Array(local.buffer), n, comp);
    const c = new DataView(new ArrayBuffer(46));
    c.setUint32(0, 0x02014b50, true);
    c.setUint16(4, 20, true);
    c.setUint16(6, 20, true);
    c.setUint16(8, 0x0800, true);
    c.setUint16(10, 8, true);
    c.setUint32(16, crc, true);
    c.setUint32(20, comp.length, true);
    c.setUint32(24, datos.length, true);
    c.setUint16(28, n.length, true);
    c.setUint32(42, offset, true);
    central.push(new Uint8Array(c.buffer), n);
    offset += 30 + n.length + comp.length;
  }
  const largoCentral = central.reduce((t, p) => t + p.length, 0);
  const finCentral = new DataView(new ArrayBuffer(22));
  finCentral.setUint32(0, 0x06054b50, true);
  finCentral.setUint16(8, archivos.size, true);
  finCentral.setUint16(10, archivos.size, true);
  finCentral.setUint32(12, largoCentral, true);
  finCentral.setUint32(16, offset, true);
  return new Blob([...partes, ...central, new Uint8Array(finCentral.buffer)], {
    type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  });
}

// ------------------------------------------------------------- lectura

const TOKEN = /<(\/?)w:(p|r|t|tab|br|cr|noBreakHyphen)\b([^>]*?)(\/?)>/g;
const EXTRA = { tab: "\t", br: "\n", cr: "\n", noBreakHyphen: "-" };

function desescapar(t) {
  return t.replace(/&(#x[0-9a-fA-F]+|#\d+|amp|lt|gt|quot|apos);/g, (_, e) => {
    if (e[0] === "#") return String.fromCodePoint(e[1] === "x" ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10));
    return { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" }[e];
  });
}

export function mapear(xml) {
  const partes = [];
  let largo = 0;
  const piezas = [];
  const runs = [];
  const pila = [];
  let dentroT = false;
  let inicioT = 0;
  for (const m of xml.matchAll(TOKEN)) {
    const [, cierre, nombre, , vacio] = m;
    const fin = m.index + m[0].length;
    if (nombre === "t") {
      if (cierre) {
        if (dentroT) {
          const trozo = desescapar(xml.slice(inicioT, m.index));
          if (trozo) {
            piezas.push({ inicio: largo, fin: largo + trozo.length, run: pila.length ? pila[pila.length - 1] : -1 });
            partes.push(trozo);
            largo += trozo.length;
          }
        }
        dentroT = false;
      } else if (!vacio) {
        dentroT = true;
        inicioT = fin;
      }
      continue;
    }
    if (nombre === "r") {
      if (cierre) { if (pila.length) runs[pila.pop()][1] = fin; }
      else if (!vacio) { runs.push([m.index, fin, pila.length]); pila.push(runs.length - 1); }
      continue;
    }
    if (cierre) {
      if (nombre === "p") { partes.push("\n"); largo += 1; }
      continue;
    }
    if (EXTRA[nombre]) {
      piezas.push({ inicio: largo, fin: largo + 1, run: pila.length ? pila[pila.length - 1] : -1 });
      partes.push(EXTRA[nombre]);
      largo += 1;
    }
  }
  let texto = partes.join("");
  if (texto.endsWith("\n")) texto = texto.slice(0, -1);
  return { texto, piezas, runs };
}

export async function leerDocx(archivo) {
  const buf = new Uint8Array(await archivo.arrayBuffer());
  const zip = await leerZip(buf);
  const dec = new TextDecoder();
  const doc = zip.get("word/document.xml");
  if (!doc) throw new Error("El .docx no tiene word/document.xml.");
  const cuerpo = mapear(dec.decode(doc)).texto;
  let texto = cuerpo;
  for (const [ruta, titulo] of [["word/footnotes.xml", "Notas al pie"], ["word/endnotes.xml", "Notas"]]) {
    if (!zip.has(ruta)) continue;
    const notas = mapear(dec.decode(zip.get(ruta))).texto.trim();
    if (notas) texto += `\n\n[${titulo}]\n${notas}`;
  }
  return { texto, largoCuerpo: cuerpo.length, zip };
}

// ------------------------------------------------------------ anotación

const RUN_SIMPLE = /^(<w:r\b[^>]*>)(<w:rPr>[\s\S]*?<\/w:rPr>)?(<w:t\b[^>]*>)([^<]*)(<\/w:t>)(<\/w:r>)$/;

function indiceEscapado(escapado, k) {
  let i = 0;
  let leidos = 0;
  while (i < escapado.length && leidos < k) {
    if (escapado[i] === "&") {
      const f = escapado.indexOf(";", i);
      i = f > 0 ? f + 1 : i + 1;
    } else i += 1;
    leidos += 1;
  }
  return i;
}

export function partirRuns(xml, cortes) {
  for (const corte of [...new Set(cortes)].sort((a, b) => b - a)) {
    const mapa = mapear(xml);
    const pieza = mapa.piezas.find((p) => p.inicio < corte && corte < p.fin && p.run >= 0);
    if (!pieza) continue;
    const [a, b] = mapa.runs[pieza.run];
    const m = RUN_SIMPLE.exec(xml.slice(a, b));
    if (!m) continue;
    let [, abre, props, abreT, texto, cierraT, cierra] = m;
    props = props || "";
    const k = indiceEscapado(texto, corte - pieza.inicio);
    if (!abreT.includes("xml:space")) abreT = abreT.slice(0, -1) + ' xml:space="preserve">';
    const nuevo = `${abre}${props}${abreT}${texto.slice(0, k)}${cierraT}${cierra}${abre}${props}${abreT}${texto.slice(k)}${cierraT}${cierra}`;
    xml = xml.slice(0, a) + nuevo + xml.slice(b);
  }
  return xml;
}

export function anotarXml(xml, notas, primerId) {
  xml = partirRuns(xml, notas.flatMap((n) => [n.inicio, n.fin]));
  const mapa = mapear(xml);
  const inserciones = [];
  const ids = [];
  const sinAncla = [];
  let siguiente = primerId;
  for (const nota of notas) {
    const piezas = mapa.piezas.filter((p) => p.fin > nota.inicio && p.inicio < nota.fin && p.run >= 0);
    if (!piezas.length) { sinAncla.push(nota); ids.push(-1); continue; }
    const a = mapa.runs[piezas[0].run];
    const b = mapa.runs[piezas[piezas.length - 1].run];
    if (a[2] !== b[2] || a[0] > b[1]) { sinAncla.push(nota); ids.push(-1); continue; }
    const n = siguiente++;
    ids.push(n);
    inserciones.push([a[0], 1, `<w:commentRangeStart w:id="${n}"/>`]);
    inserciones.push([b[1], 0, `<w:commentRangeEnd w:id="${n}"/><w:r><w:commentReference w:id="${n}"/></w:r>`]);
  }
  inserciones.sort((x, y) => y[0] - x[0] || y[1] - x[1]);
  for (const [pos, , texto] of inserciones) xml = xml.slice(0, pos) + texto + xml.slice(pos);
  return { xml, ids, sinAncla };
}

const NO_XML = /[\x00-\x08\x0b\x0c\x0e-\x1f]/g;
const esc = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(NO_XML, "");

function comentario(id, parrafos, fecha) {
  const cuerpo = parrafos.map((p) => `<w:p><w:r><w:t xml:space="preserve">${esc(p)}</w:t></w:r></w:p>`).join("");
  return `<w:comment w:id="${id}" w:author="verifica-citas" w:date="${fecha}" w:initials="VC">${cuerpo}</w:comment>`;
}

const NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
const TIPO_COMENTARIOS = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml";
const REL_COMENTARIOS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments";

// Devuelve el mapa de archivos del .docx anotado (para escribirZip) y cuántas notas se anclaron.
export function anotarArchivos(zip, notas, fecha) {
  const dec = new TextDecoder();
  const enc = new TextEncoder();
  const archivos = new Map(zip);
  const doc = dec.decode(archivos.get("word/document.xml"));
  let comentarios = archivos.has("word/comments.xml") ? dec.decode(archivos.get("word/comments.xml")) : "";
  const ids = [...comentarios.matchAll(/<w:comment\b[^>]*\bw:id="(\d+)"/g)].map((m) => parseInt(m[1], 10));
  const primerId = ids.length ? Math.max(...ids) + 1 : 0;
  const r = anotarXml(doc, notas, primerId);
  const bloques = notas.map((n, i) => (r.ids[i] >= 0 ? comentario(r.ids[i], n.parrafos, fecha) : "")).join("");
  if (comentarios) {
    const auto = /<w:comments\b[^>]*?\s*\/>/.exec(comentarios);
    if (auto) {
      const raiz = auto[0].slice(0, -2).trimEnd() + ">";
      comentarios = comentarios.slice(0, auto.index) + raiz + bloques + "</w:comments>" + comentarios.slice(auto.index + auto[0].length);
    } else {
      comentarios = comentarios.replace("</w:comments>", bloques + "</w:comments>");
    }
  } else {
    comentarios = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:comments xmlns:w="${NS_W}">${bloques}</w:comments>`;
    let tipos = dec.decode(archivos.get("[Content_Types].xml"));
    if (!tipos.includes("/word/comments.xml")) {
      tipos = tipos.replace("</Types>", `<Override PartName="/word/comments.xml" ContentType="${TIPO_COMENTARIOS}"/></Types>`);
      archivos.set("[Content_Types].xml", enc.encode(tipos));
    }
    let rels = dec.decode(archivos.get("word/_rels/document.xml.rels"));
    if (!rels.includes(REL_COMENTARIOS)) {
      const usados = new Set([...rels.matchAll(/Id="([^"]+)"/g)].map((m) => m[1]));
      let k = 1;
      while (usados.has(`rIdVC${k}`)) k++;
      rels = rels.replace("</Relationships>", `<Relationship Id="rIdVC${k}" Type="${REL_COMENTARIOS}" Target="comments.xml"/></Relationships>`);
      archivos.set("word/_rels/document.xml.rels", enc.encode(rels));
    }
  }
  archivos.set("word/document.xml", enc.encode(r.xml));
  archivos.set("word/comments.xml", enc.encode(comentarios));
  return { archivos, anotadas: r.ids.filter((i) => i >= 0).length, sinAncla: r.sinAncla };
}

function recortarTexto(texto, limite = 700) {
  const t = texto.split("\n").map((l) => l.trim()).filter((l) => l && !l.startsWith("*")).join(" ");
  return t.length <= limite ? t : t.slice(0, t.lastIndexOf(" ", limite - 1)) + " …";
}

// Mismo texto que notas_de_resultados() en Python.
export function notasDeResultados(resultados, abreviaturas, largoCuerpo, { todas = false, tesis = [] } = {}) {
  const grupos = new Map();
  const fuera = [];
  for (const r of resultados) {
    if (r.cita.inicio >= largoCuerpo) {
      if (r.estado !== "vigente" || r.comentar || todas) fuera.push(r);
      continue;
    }
    if (r.estado === "vigente" && !r.comentar && !todas) continue;
    const k = `${r.cita.inicio}:${r.cita.fin}`;
    if (!grupos.has(k)) grupos.set(k, []);
    grupos.get(k).push(r);
  }
  const nombreLey = (c) => abreviaturas[c.ley.ley?.slug ?? ""] || (c.ley.ley ? c.ley.ley.nombre : c.ley.escrito);
  const notas = [];
  for (const rs of grupos.values()) {
    const parrafos = [];
    for (const r of rs) {
      parrafos.push(`${rotuloDe(r).toUpperCase()} · ${describir(r.cita)} · ${nombreLey(r.cita)}`);
      parrafos.push(r.motivo);
      for (const a of r.avisos) parrafos.push(`Aviso: ${a}`);
      if (r.textoVigente && (r.estado === "reformado" || r.estado === "derogado")) {
        const cual = r.vigorVigente && r.textoFecha !== r.textoVigente ? `Texto que entra en vigor el ${dof(r.vigorVigente)}` : "Texto más reciente del archivo";
        parrafos.push(`${cual} (versión ${r.estatal ? "del" : "DOF"} ${dof(r.versionVigente)}): ${recortarTexto(r.textoVigente)}`);
      }
    }
    parrafos.push(`Revisado con verifica-citas. No constituye opinión legal; sólo ${rs.some((r) => r.estatal) ? "el periódico oficial del estado" : "el DOF"} es fuente auténtica.`);
    notas.push({ inicio: rs[0].cita.inicio, fin: rs[0].cita.fin, parrafos });
  }
  const tesisFuera = [];
  for (const t of tesis) {
    const problema = t.estado !== "enlazada" || t.avisos.length > 0;
    if (t.inicio >= largoCuerpo) {
      if (problema || todas) tesisFuera.push(t);
      continue;
    }
    if (!(problema || todas)) continue;
    const parrafos = [`${ESTADOS_TESIS[t.estado].toUpperCase()} · ${describirTesis(t)}${t.organo ? " · " + t.organo : ""}`, t.motivo];
    for (const a of t.avisos) parrafos.push(`Aviso: ${a}`);
    if (t.url) parrafos.push(`Ficha en el SJF: ${t.url}`);
    parrafos.push("verifica-citas revisa el formato de la tesis y la enlaza al SJF; no comprueba que exista ni lo que dice. No constituye opinión legal.");
    notas.push({ inicio: t.inicio, fin: t.fin, parrafos });
  }
  if (resultados.length || tesis.length) {
    const resumen = [];
    if (resultados.length) {
      const conteo = new Map();
      for (const r of resultados) conteo.set(rotuloDe(r), (conteo.get(rotuloDe(r)) || 0) + 1);
      resumen.push(
        `verifica-citas: ${resultados.length} cita(s) encontradas. Fecha de referencia: ${dof((resultados.find((r) => !r.cita.fecha) ?? resultados[0]).fecha)}.`,
        [...conteo].map(([k, v]) => `${k}: ${v}`).join("; ") + ".",
      );
    }
    if (tesis.length) {
      const conteoT = new Map();
      for (const t of tesis) conteoT.set(t.estado, (conteoT.get(t.estado) || 0) + 1);
      resumen.push(`Tesis del SJF: ${tesis.length}; ` + [...conteoT].map(([k, v]) => `${ESTADOS_TESIS[k]}: ${v}`).join("; ") + ".");
    }
    if (fuera.length) {
      resumen.push("En notas al pie (no se anotan ahí): " + fuera.map((r) => `${describir(r.cita)} ${abreviaturas[r.cita.ley.ley?.slug ?? ""] || ""}: ${rotuloDe(r)}`).join("; ") + ".");
    }
    if (tesisFuera.length) {
      resumen.push("Tesis en notas al pie (no se anotan ahí): " + tesisFuera.map((t) => `${describirTesis(t)}: ${ESTADOS_TESIS[t.estado]}`).join("; ") + ".");
    }
    resumen.push("Revisa cada comentario contra el texto oficial. No constituye opinión legal.");
    notas.unshift({ inicio: 0, fin: 1, parrafos: resumen });
  }
  return { notas, fuera };
}
