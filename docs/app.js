// Interfaz del sitio. Toda la lógica de citas está en verifica.js.
import { configurar, crearCatalogo, describir, describirTesis, dof, ESTADOS, ESTADOS_TESIS, extraer, extraerTesis, hoyMx, verificar, fracciones, apartado } from "./verifica.js";
import { anotarArchivos, escribirZip, leerDocx, notasDeResultados } from "./docx.js";

const $ = (id) => document.getElementById(id);
const ORDEN = ["no_existe", "invalido", "derogado", "reformado", "sin_ley", "no_cubierta", "vigente"];
const leyes = new Map(); // slug -> índice cargado
let catalogo = null;
let cat = null;
let docxCargado = null; // { nombre, texto, largoCuerpo, zip } del último .docx abierto
let ultimos = null; // resultados de la última verificación
let ultimasTesis = []; // tesis de la última verificación
const ORDEN_TESIS = ["registro_invalido", "sin_registro", "enlazada"];

const EJEMPLO = `DICTAMEN

Con fundamento en los artículos 14 y 16 constitucionales, así como en el art. 17-A del CFF y en el artículo 69-B del Código Fiscal de la Federación, se analiza la operación.

1. La empresa contratante debía cerciorarse de las obligaciones de la contratista conforme al artículo 15-A de la LFT. La indemnización por despido se rige por el artículo 48 de la Ley Federal del Trabajo y el artículo 50 del mismo ordenamiento.

2. La jornada pactada respeta el artículo 123, apartado A, fracción IV, de la Constitución, y la prescripción de las acciones se rige por el artículo 1011 de la LFT.

3. No son objeto de protección los textos legislativos (fracción VIII del art. 14 de la LFDA) ni los refranes, según el artículo 14, fracción XI, de la Ley Federal del Derecho de Autor.

4. El grupo de sociedades tributa conforme al artículo 59 de la LISR. La tasa aplicable está en el artículo 1o. de la Ley del Impuesto al Valor Agregado y el permiso se otorgó con base en el artículo 12 de la Ley de la Industria Eléctrica.

5. En términos del artículo 5 de esta Ley, el plazo es de diez días.`;

function esc(t) {
  return t.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function aviso(msg, error = false) {
  const n = $("estado-carga");
  n.textContent = msg;
  n.classList.toggle("error", error);
}

async function json(ruta) {
  const r = await fetch(ruta, { cache: "no-cache" });
  if (!r.ok) throw new Error(`No se pudo cargar ${ruta} (${r.status}).`);
  return r.json();
}

async function iniciar() {
  try {
    const [patrones, nombres, cata] = await Promise.all([json("data/patrones.json"), json("data/nombres.json"), json("data/catalogo.json")]);
    configurar(patrones);
    cat = crearCatalogo(nombres);
    catalogo = cata;
  } catch (e) {
    aviso(e.message, true);
    return;
  }
  $("fecha").value = hoyMx();
  const sel = $("omision");
  for (const l of [...catalogo.leyes].sort((a, b) => a.abreviatura.localeCompare(b.abreviatura))) {
    const o = document.createElement("option");
    o.value = l.slug;
    o.textContent = `${l.abreviatura} · ${l.titulo.split(", Reglamentaria")[0]}`;
    sel.append(o);
  }
  const lm = catalogo.leyes_mx;
  $("datos-info").textContent = `Índice de ${catalogo.leyes.length} ordenamientos construido el ${dof(catalogo.generado)} desde leyes-mx (commit ${lm.commit.slice(0, 7)}, ${dof(lm.fecha)}).`;
  mostrarHallazgo();
  $("verificar").addEventListener("click", correr);
  // El ejemplo se verifica al 01-06-2025 para que aparezcan citas reformadas después de esa fecha.
  $("ejemplo").addEventListener("click", () => { $("texto").value = EJEMPLO; $("fecha").value = "2025-06-01"; correr(); });
  $("limpiar").addEventListener("click", () => { $("texto").value = ""; $("resultados").hidden = true; aviso(""); });
  $("archivo").addEventListener("change", abrirArchivo);
  $("descargar").addEventListener("click", descargarDocx);
  $("texto").addEventListener("keydown", (e) => { if ((e.metaKey || e.ctrlKey) && e.key === "Enter") correr(); });
}

// Hallazgo del propio linter, calculado de data/remisiones.json (se rehace cada semana).
async function mostrarHallazgo() {
  try {
    const d = await json("data/remisiones.json");
    const hoy = hoyMx();
    const rotas = d.remisiones.filter((r) => !r.rota_desde || r.rota_desde <= hoy);
    const articulos = new Set(rotas.map((r) => `${r.ley} ${r.articulo}`)).size;
    const leyes = new Set(rotas.map((r) => r.ley)).size;
    const ejemplo = rotas.some((r) => r.ley === "ccf" && r.articulo === "23") ? " Por ejemplo, el artículo 23 del CCF remite al 435, que ya estaba derogado cuando se escribió la remisión." : "";
    const p = $("hallazgo");
    p.innerHTML = `<b>También revisó las propias leyes:</b> ${articulos} artículos vigentes de ${leyes} leyes federales remiten a algo derogado o que no existe.${esc(ejemplo)} <a href="remisiones.html">Ver el reporte →</a>`;
    p.hidden = false;
  } catch {
    // Sin reporte no se muestra nada.
  }
}

async function abrirArchivo(e) {
  const archivo = e.target.files[0];
  if (!archivo) return;
  try {
    aviso(`Leyendo ${archivo.name}…`);
    let texto;
    if (/\.docx$/i.test(archivo.name)) {
      const d = await leerDocx(archivo);
      texto = d.texto;
      docxCargado = { nombre: archivo.name, ...d };
    } else {
      texto = await archivo.text();
      docxCargado = null;
    }
    $("texto").value = texto;
    aviso(`${archivo.name}: ${texto.length.toLocaleString("es-MX")} caracteres, leídos en tu navegador.`);
    correr();
  } catch (err) {
    aviso(`No se pudo leer ${archivo.name}: ${err.message}`, true);
  } finally {
    e.target.value = "";
  }
}

async function cargarLeyes(slugs) {
  const info = new Map(catalogo.leyes.map((l) => [l.slug, l]));
  // Una ley puede tener nombre en nombres.json y no estar todavía en el índice.
  const faltan = slugs.filter((s) => !leyes.has(s) && info.has(s));
  if (!faltan.length) return;
  const mb = faltan.reduce((t, s) => t + (info.get(s)?.bytes || 0), 0) / 1e6;
  aviso(`Descargando el historial de ${faltan.map((s) => info.get(s)?.abreviatura || s).join(", ")} (${mb.toFixed(1)} MB sin comprimir)…`);
  await Promise.all(faltan.map(async (s) => leyes.set(s, await json(`data/leyes/${s}.json`))));
}

async function correr() {
  const boton = $("verificar");
  const texto = $("texto").value;
  if (!texto.trim()) { aviso("Pega un texto o abre un archivo."); return; }
  boton.disabled = true;
  try {
    const fecha = $("fecha").value || hoyMx();
    const citas = extraer(texto, cat, { leyPorOmision: $("omision").value || null });
    const slugs = [...new Set(citas.map((c) => c.ley.ley && c.ley.ley.slug).filter(Boolean))];
    await cargarLeyes(slugs);
    const datos = { ley: (s) => leyes.get(s) };
    const resultados = citas.map((c) => verificar(c, datos, fecha));
    const tesis = extraerTesis(texto);
    ultimos = resultados;
    ultimasTesis = tesis;
    pintar(texto, resultados, fecha, tesis);
    prepararDescarga(texto);
    const partes = [];
    if (resultados.length) partes.push(`${resultados.length} cita(s) revisadas al ${dof(fecha)}`);
    if (tesis.length) partes.push(`${tesis.length} tesis del SJF`);
    aviso(partes.length ? partes.join("; ") + "." : "No se encontraron citas a artículos ni tesis.");
  } catch (e) {
    aviso(e.message, true);
  } finally {
    boton.disabled = false;
  }
}

function pintar(texto, resultados, fecha, tesis = []) {
  $("resultados").hidden = false;
  // Resumen
  const cuenta = {};
  for (const r of resultados) cuenta[r.estado] = (cuenta[r.estado] || 0) + 1;
  const cuentaT = {};
  for (const t of tesis) cuentaT[t.estado] = (cuentaT[t.estado] || 0) + 1;
  $("resumen").innerHTML = ORDEN.filter((e) => cuenta[e]).map((e) => `<span class="chip ${e}">${esc(ESTADOS[e])}: ${cuenta[e]}</span>`).join("")
    + ORDEN_TESIS.filter((e) => cuentaT[e]).map((e) => `<span class="chip t-${e}">Tesis · ${esc(ESTADOS_TESIS[e])}: ${cuentaT[e]}</span>`).join("");

  // Texto marcado: un <mark> por grupo de cita, con el color del peor estado.
  const grupos = new Map();
  resultados.forEach((r, i) => {
    const k = `${r.cita.inicio}:${r.cita.fin}`;
    if (!grupos.has(k)) grupos.set(k, { inicio: r.cita.inicio, fin: r.cita.fin, ids: [], peor: "vigente" });
    const g = grupos.get(k);
    g.ids.push(i);
    if (ORDEN.indexOf(r.estado) < ORDEN.indexOf(g.peor)) g.peor = r.estado;
  });
  tesis.forEach((t, i) => grupos.set(`t${t.inicio}:${t.fin}`, { inicio: t.inicio, fin: t.fin, ids: [], tesis: i, peor: `t-${t.estado}`, titulo: `Tesis · ${ESTADOS_TESIS[t.estado]}` }));
  let html = "";
  let pos = 0;
  for (const g of [...grupos.values()].sort((a, b) => a.inicio - b.inicio)) {
    if (g.inicio < pos) continue;
    html += esc(texto.slice(pos, g.inicio));
    const datosMarca = g.tesis !== undefined ? `data-tesis="${g.tesis}"` : `data-ids="${g.ids.join(",")}"`;
    html += `<mark class="${g.peor}" ${datosMarca} tabindex="0" title="${esc(g.titulo || ESTADOS[g.peor])}"><span>${esc(texto.slice(g.inicio, g.fin))}</span></mark>`;
    pos = g.fin;
  }
  html += esc(texto.slice(pos));
  const marcado = $("marcado");
  marcado.innerHTML = html;
  marcado.querySelectorAll("mark").forEach((m) => {
    const ir = () => (m.dataset.tesis !== undefined ? activarTesis(Number(m.dataset.tesis), m) : activar(m.dataset.ids.split(",").map(Number), m));
    m.addEventListener("click", ir);
    m.addEventListener("keydown", (e) => { if (e.key === "Enter") ir(); });
  });

  // Lista
  $("lista").innerHTML = resultados.map((r, i) => tarjeta(r, i, fecha)).join("") || `<li class="nota">Sin citas a artículos.</li>`;
  $("bloque-tesis").hidden = !tesis.length;
  $("lista-tesis").innerHTML = tesis.map((t, i) => tarjetaTesis(t, i)).join("");
  $("lista").querySelectorAll("details").forEach((d) => {
    d.addEventListener("toggle", () => d.open && irAFraccion(d));
    if (d.open) irAFraccion(d);
  });
}

// Desplaza cada recuadro de texto hasta la fracción citada.
function irAFraccion(d) {
  d.querySelectorAll("pre.articulo").forEach((pre) => {
    const marca = pre.querySelector(".resaltar");
    if (marca) pre.scrollTop = Math.max(0, marca.offsetTop - 12);
  });
}

function prepararDescarga(texto) {
  const caja = $("descarga");
  const vale = docxCargado && docxCargado.texto === texto;
  caja.hidden = !vale;
  if (vale) $("descarga-nombre").textContent = docxCargado.nombre;
}

async function descargarDocx() {
  if (!docxCargado || !ultimos) return;
  const boton = $("descargar");
  boton.disabled = true;
  try {
    const abrev = Object.fromEntries(catalogo.leyes.map((l) => [l.slug, l.abreviatura]));
    const { notas, fuera } = notasDeResultados(ultimos, abrev, docxCargado.largoCuerpo, { todas: $("anotar-todas").checked, tesis: ultimasTesis });
    const fecha = new Date().toISOString().replace(/\.\d+Z$/, "Z");
    const { archivos, anotadas, sinAncla } = anotarArchivos(docxCargado.zip, notas, fecha);
    const blob = await escribirZip(archivos);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = docxCargado.nombre.replace(/\.docx$/i, "") + ".verificado.docx";
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    const extra = (sinAncla.length ? `; ${sinAncla.length} sin ancla` : "") + (fuera.length ? `; ${fuera.length} en notas al pie, listadas en el comentario de resumen` : "");
    aviso(`Listo: ${anotadas} comentario(s) en ${a.download}${extra}. El archivo se generó en tu navegador.`);
  } catch (e) {
    aviso(`No se pudo generar el .docx: ${e.message}`, true);
  } finally {
    boton.disabled = false;
  }
}

function activar(ids, mark) {
  document.querySelectorAll(".activa").forEach((e) => e.classList.remove("activa"));
  mark?.classList.add("activa");
  ids.forEach((id, n) => {
    const li = $(`cita-${id}`);
    if (!li) return;
    li.classList.add("activa");
    if (n === 0) {
      const d = li.querySelector("details");
      if (d) { d.open = true; irAFraccion(d); }
      li.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  });
}

function activarTesis(i, mark) {
  document.querySelectorAll(".activa").forEach((e) => e.classList.remove("activa"));
  mark?.classList.add("activa");
  const li = $(`tesis-${i}`);
  if (!li) return;
  li.classList.add("activa");
  li.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function tarjetaTesis(t, i) {
  const avisos = t.avisos.length ? `<ul class="avisos">${t.avisos.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : "";
  const detalle = [t.organo, t.tipo === "jurisprudencia" ? "jurisprudencia" : t.tipo === "aislada" ? "tesis aislada" : null, t.epoca ? `${t.epoca}a. Época` : null].filter(Boolean).join(" · ");
  const enlace = t.url ? `<a class="enlace" href="${esc(t.url)}" rel="noreferrer" target="_blank">Abrir la ficha en el SJF ↗</a>` : "";
  return `<li id="tesis-${i}" class="cita t-${t.estado}">
    <div class="cita-cab"><span class="chip t-${t.estado}">${esc(ESTADOS_TESIS[t.estado])}</span><span class="cita-ref">${esc(describirTesis(t))}</span>${detalle ? `<span class="cita-ley">${esc(detalle)}</span>` : ""}</div>
    <p class="motivo">${esc(t.motivo)}</p>${avisos}${enlace}
  </li>`;
}

function nombreLey(c) {
  if (c.ley.ley) return c.ley.ley.nombre;
  return c.ley.escrito || "Ley no indicada";
}

function lineasConFormato(texto, cita) {
  // Notas editoriales en gris; la fracción citada, resaltada.
  let objetivo = null;
  if (cita.fraccion) {
    const base = cita.apartado ? apartado(texto, cita.apartado) || texto : texto;
    const k = cita.fraccion.toLowerCase().replaceAll(" ", "-");
    objetivo = fracciones(base).get(k) || null;
  }
  const marcar = new Set(objetivo ? objetivo.split("\n") : []);
  return texto.split("\n").map((ln) => {
    const t = ln.trim();
    if (/^\*(?!\*)(.+?)\*$/.test(t)) return `<span class="nota-ed">${esc(t.slice(1, -1))}</span>`;
    if (marcar.has(ln) && t) return `<span class="resaltar">${esc(ln)}</span>`;
    return esc(ln);
  }).join("\n");
}

function tarjeta(r, i, fecha) {
  const c = r.cita;
  const abrev = c.ley.ley && c.ley.ley.slug ? (catalogo.leyes.find((l) => l.slug === c.ley.ley.slug)?.abreviatura || "") : "";
  const ref = `${describir(c)}${abrev ? " · " + abrev : ""}`;
  const avisos = r.avisos.length ? `<ul class="avisos">${r.avisos.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : "";
  let textos = "";
  const distinto = r.textoFecha && r.textoVigente && r.textoFecha !== r.textoVigente;
  const columnas = [];
  if (distinto) columnas.push(`<div><h3>Al ${esc(dof(r.fecha))} · versión ${r.estatal ? "del" : "DOF"} ${esc(dof(r.versionFecha))}</h3><pre class="articulo">${lineasConFormato(r.textoFecha, c)}</pre></div>`);
  const futuro = r.vigorVigente && r.textoFecha !== r.textoVigente;
  const cual = futuro ? `Texto que entra en vigor el ${dof(r.vigorVigente)}` : "Texto vigente";
  if (r.textoVigente) columnas.push(`<div><h3>${esc(cual)} · versión ${r.estatal ? "del" : "DOF"} ${esc(dof(r.versionVigente))}</h3><pre class="articulo">${lineasConFormato(r.textoVigente, c)}</pre></div>`);
  else if (r.textoFecha) columnas.push(`<div><h3>Texto al ${esc(dof(r.fecha))} · versión ${r.estatal ? "del" : "DOF"} ${esc(dof(r.versionFecha))}</h3><pre class="articulo">${lineasConFormato(r.textoFecha, c)}</pre></div>`);
  if (columnas.length) {
    const abrir = r.estado === "reformado" ? " open" : "";
    const titulo = distinto ? (futuro ? "Texto a la fecha y texto que entrará en vigor" : "Texto a la fecha y texto vigente") : futuro ? "Texto que entrará en vigor" : "Texto vigente del artículo";
    textos = `<details${abrir}><summary>${titulo}${r.etiquetaLey ? " · " + esc(r.etiquetaLey) : ""}</summary><div class="textos${columnas.length > 1 ? " dos" : ""}">${columnas.join("")}</div>${r.enlace ? `<a class="enlace" href="${esc(r.enlace)}" rel="noreferrer">${r.enlace.includes("scjn.gob.mx") ? "Ver en la Suprema Corte" : r.enlace.includes("github.com") ? "Ver en leyes-mx" : "Ver la fuente"} ↗</a>` : ""}</details>`;
  }
  return `<li id="cita-${i}" class="cita ${r.estado}">
    <div class="cita-cab"><span class="chip ${r.estado}">${esc(ESTADOS[r.estado])}</span><span class="cita-ref">${esc(ref)}</span><span class="cita-ley">${esc(nombreLey(c))}</span></div>
    <p class="cita-texto">«${esc(c.texto)}»</p>
    <p class="motivo">${esc(r.motivo)}</p>${avisos}${textos}
  </li>`;
}

iniciar();
