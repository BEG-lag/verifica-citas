// Lectura de .docx en el navegador, sin bibliotecas: un .docx es un ZIP con
// word/document.xml (y notas al pie en word/footnotes.xml). Se descomprime con
// DecompressionStream("deflate-raw"), que traen los navegadores actuales.

async function inflar(bytes) {
  const flujo = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(flujo).arrayBuffer());
}

function entradas(buf) {
  const vista = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  // Fin del directorio central: firma 0x06054b50 en los últimos 64 KB.
  let fin = -1;
  for (let i = buf.length - 22; i >= Math.max(0, buf.length - 65557); i--) {
    if (vista.getUint32(i, true) === 0x06054b50) { fin = i; break; }
  }
  if (fin < 0) throw new Error("El archivo no parece un .docx (ZIP) válido.");
  const total = vista.getUint16(fin + 10, true);
  let pos = vista.getUint32(fin + 16, true);
  const salida = new Map();
  const dec = new TextDecoder();
  for (let n = 0; n < total; n++) {
    if (vista.getUint32(pos, true) !== 0x02014b50) break;
    const metodo = vista.getUint16(pos + 10, true);
    const comprimido = vista.getUint32(pos + 20, true);
    const largoNombre = vista.getUint16(pos + 28, true);
    const largoExtra = vista.getUint16(pos + 30, true);
    const largoComentario = vista.getUint16(pos + 32, true);
    const local = vista.getUint32(pos + 42, true);
    const nombre = dec.decode(buf.subarray(pos + 46, pos + 46 + largoNombre));
    salida.set(nombre, { metodo, comprimido, local });
    pos += 46 + largoNombre + largoExtra + largoComentario;
  }
  return { salida, vista };
}

async function leerEntrada(buf, vista, e) {
  const largoNombre = vista.getUint16(e.local + 26, true);
  const largoExtra = vista.getUint16(e.local + 28, true);
  const inicio = e.local + 30 + largoNombre + largoExtra;
  const datos = buf.subarray(inicio, inicio + e.comprimido);
  const bytes = e.metodo === 0 ? datos : await inflar(datos);
  return new TextDecoder().decode(bytes);
}

const W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";

function textoXml(xml) {
  const doc = new DOMParser().parseFromString(xml, "application/xml");
  const parrafos = [];
  for (const p of doc.getElementsByTagNameNS(W, "p")) {
    let t = "";
    const recorrer = (nodo) => {
      for (const h of nodo.childNodes) {
        if (h.namespaceURI === W && h.localName === "t") t += h.textContent;
        else if (h.namespaceURI === W && h.localName === "tab") t += "\t";
        else if (h.namespaceURI === W && (h.localName === "br" || h.localName === "cr")) t += "\n";
        else if (h.namespaceURI === W && h.localName === "noBreakHyphen") t += "-";
        else if (h.nodeType === 1 && h.localName !== "p") recorrer(h);
      }
    };
    recorrer(p);
    parrafos.push(t);
  }
  return parrafos.join("\n");
}

export async function leerDocx(archivo) {
  const buf = new Uint8Array(await archivo.arrayBuffer());
  const { salida, vista } = entradas(buf);
  const doc = salida.get("word/document.xml");
  if (!doc) throw new Error("El .docx no tiene word/document.xml.");
  let texto = textoXml(await leerEntrada(buf, vista, doc));
  for (const [ruta, titulo] of [["word/footnotes.xml", "Notas al pie"], ["word/endnotes.xml", "Notas"]]) {
    const e = salida.get(ruta);
    if (!e) continue;
    const notas = textoXml(await leerEntrada(buf, vista, e)).trim();
    if (notas) texto += `\n\n[${titulo}]\n${notas}`;
  }
  return texto;
}
