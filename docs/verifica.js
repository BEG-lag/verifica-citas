// verifica-citas en el navegador: extractor y verificador de citas legales.
//
// Es un port de src/verifica_citas/{texto,articulos,leyes,extraer,verificar}.py.
// Las expresiones regulares NO se copian a mano: vienen de data/patrones.json, que
// genera Python, así que las dos implementaciones reconocen las mismas citas. Las
// pruebas (tests/js/evaluar.mjs) corren el mismo conjunto de casos en ambas.
//
// Todo corre en el navegador: el texto nunca sale de la página. Sólo se descargan
// los índices de las leyes citadas (data/leyes/<slug>.json), que son públicos.

// ------------------------------------------------------------------ texto

const ACENTOS = {
  "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u",
  "à": "a", "è": "e", "ì": "i", "ò": "o", "ù": "u",
  "\u00a0": " ", "\u202f": " ", "\u2009": " ",
  "\u2011": "-", "\u2013": "-", "\u2014": "-", "\u2010": "-",
  "º": "o", "°": "o", "ª": "a",
};

export function doblar(texto) {
  // Por unidades de código de JS: la salida tiene la misma longitud que la entrada.
  let out = "";
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    let bajo = c.toLowerCase();
    if (bajo.length !== 1) bajo = c;
    out += ACENTOS[bajo] ?? bajo;
  }
  return out;
}

export function normalizarEspacios(t) {
  return t.replace(/\s+/g, " ").trim();
}

const ROMANOS = { i: 1, v: 5, x: 10, l: 50, c: 100 };

export function enteroARomano(n) {
  const pares = [[100, "C"], [90, "XC"], [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]];
  let s = "";
  for (const [v, l] of pares) while (n >= v) { s += l; n -= v; }
  return s;
}

export function romanoAEntero(r) {
  r = r.toLowerCase();
  if (!r || [...r].some((c) => !(c in ROMANOS))) return null;
  let total = 0;
  for (let i = 0; i < r.length; i++) {
    const v = ROMANOS[r[i]];
    if (i + 1 < r.length && ROMANOS[r[i + 1]] > v) total -= v; else total += v;
  }
  return enteroARomano(total).toLowerCase() === r ? total : null;
}

const esLetraONumero = (c) => /[\p{L}\p{N}]/u.test(c);
const esMayuscula = (c) => c !== c.toLowerCase() && c === c.toUpperCase();

// -------------------------------------------------------------- artículos

const NOTA = /^\*(?!\*)(.+?)\*$/;

export function quitarNotas(texto) {
  const lineas = texto.split("\n").filter((ln) => !NOTA.test(ln.trim()));
  return normalizarEspacios(lineas.join(" "));
}

// Las expresiones y los comentarios están en articulos.py; aquí van igual.
const NW = "[^\\p{L}\\p{N}_]";
const LB = "(?:(?<=[\\p{L}\\p{N}_])(?![\\p{L}\\p{N}_])|(?<![\\p{L}\\p{N}_])(?=[\\p{L}\\p{N}_]))";
const rx = (fuente, modo = "u") => new RegExp(fuente.replaceAll("\\W", NW).replaceAll("\\b", LB).replaceAll("\\w", "[\\p{L}\\p{N}_]").replaceAll("[" + NW + "\\d]", "(?:" + NW + "|\\d)"), modo);
const DEROGADO_PARTE = rx(String.raw`^\W*(?:se\s+)?derog\w+\W+(?:(?:el|la|los|las|su|sus)\s+)?(?:(?:primer|segund|tercer|cuart|quint|sext|septim|octav|noven|decim|ultim|penultim)\w*\s+)?(?:parrafo|fracci|inciso|apartado|numeral|punto|base|suspensi)`);
const DEROGADO_INICIO = rx(String.raw`^[(\[]?\s*(?:articulo\s+)?(?:se\s+derogan?|derogad[oa]s?)(?![a-zñ])(?:\s*[)\]])?`);
const DECRETO = rx(String.raw`^(?:\s*,?\s*(?:por|segun|mediante|conforme|en|con)\s|[\s.,;:\-]*(?:\(|\[|(?:(?:por|segun|mediante|en)\s+)?(?:el\s+)?(?:decreto|dec\.|articulo\s+\w+\s+(?:transitorio|del\s+decreto))|articulo\s+derogado|art\.\s\d|totalidad|p\.?\s?o\.?|d\.?\s?o\.?|g\.?\s?[og]\.?|b\.?\s?o\.?|poe|pog|doe|dof|periodico))`);
const DEROGADO_ERRATA = rx(String.raw`^(?:s deroga|se deroda|se doroga|derogo|drogado|deregado|dergoado|(?:se )?suprimen?|suprimid[oa]|se abroga|(?:s ?e ?)?d ?e ?r ?o ?g ?a(?: ?d ?[oa])?)(?:\W+pog)?[\W\d]*$|^\((?:der\. segun dec|reformado \[n\. de e\. derogado\]|republicada su derogacion)`);
const COLA = rx(String.raw`^\W*(?:NOTAS?\W*$|NOTAS? ?:|Nota:|REFORMA VIGENTE|OBSERVACI[OÓ]N ?:)|https?:|C A P [IÍ] T U L O|T [IÍ] T U L O|A R T [IÍ] C U L O|L I B R O|S e c c i [oó] n|\b\d{1,3} ?(?:Art[ií]culo|Fracci[oó]n) (?:derogad|reformad|adicionad)`, "mu");
const EDICION = rx(String.raw`\[N\. DE E\.(?:[^\[\]]|\[[^\]]*\])*\]|\(NOTA:[^)]*\)|^\W*N\. DE E\..*$|^> ?Nota:.*$|^Art\. \d+.*\bmediante decreto\b.*$|^publicad[oa] en el Peri[oó]dico Oficial.*$|^Cantidad del art[ií]culo actualizada.*$`, "gimu");
const VINETA = /^[·•¬\\*\s\-]+/u;
const NUMERAL = rx(String.raw`^\d{1,2}\W+(?=(?:se derog|derogad)\w*\W*$)`);
const TITULO = rx(String.raw`^(?:De|Del|Disposiciones|Inmatriculaci[oó]n|Cap[ií]tulo|T[ií]tulo|Secci[oó]n)\b[^.]{0,90}$`, "iu");
const REPUBLICADA = /^\s*\((?:REPUBLICADA|F\. DE E)[^)]*\)/iu;
const NOTA_DEROGADO = rx(String.raw`\barticulos?\b(?:(?!\bparrafo|\bfracci|\binciso).)*\bderogad[oa]s?\b`);
const NOTA_ARTICULO = rx(String.raw`^[*\s]*(?:articulos?|reformad[oa]|adicionad[oa]|reubicad[oa])\b(?!.*\b(?:parrafo|fracci|inciso|apartado|numeral|invalid|sentencia))`);
const ACCION = rx(String.raw`\b(derogad|reformad|adicionad|recorrid|reubicad|modificad|republicad)[oa]s?\b`, "gu");
const ROTULO = rx(String.raw`^[^:;\d]{3,200}?\b(?:se deroga|derogado)\W*$`);
const ACCESORIO = rx(String.raw`^(?:\(.*\)\.?$|anexo al p\.?o|\(?(?:se deroga|derogad[oa])\W*$|art(?:iculo|\.)\s.{1,20}?(?:se deroga|derogado)\b)`);
const SOLA = rx(String.raw`^(?:se deroga|derogad[oa])\W*$`);
const ROTULOS = /^(?:(?:[^\s.:;\d]+ ){0,8}[^\s.:;\d]+\. ){1,3}se deroga\.?$/u;
const SOLO_DEROGADO = rx(String.raw`\([^)]*\)|\b(?:se )?deroga(?:d[oa]s?|n)?\b|\b[ivxlc]+\b|\b[a-z]\)|\W|\d|_`, "gu");

const lasNotas = (texto) => texto.split("\n").map((ln) => ln.trim()).filter((ln) => NOTA.test(ln)).map(doblar);

function ultimaNotaDeroga(texto) {
  const acciones = lasNotas(texto).filter((n) => NOTA_ARTICULO.test(n))
    .flatMap((n) => [...n.matchAll(ACCION)].map((m) => m[1]).filter((a) => a !== "derogad" || n.replace(/^[* ]+/, "").startsWith("articulo")));
  return acciones.length > 0 && acciones[acciones.length - 1] === "derogad";
}

// Lo que sigue a la derogación es el título del capítulo siguiente, no una oración.
function esTitulo(texto) {
  const sigue = texto.replace(REPUBLICADA, "").trim();
  if (sigue.length >= 300) return false;
  return sigue === sigue.toUpperCase() || TITULO.test(sigue.replace(/^[ .]+|[ .]+$/g, "")) || !/[.;:]$/.test(sigue);
}

export function estaDerogado(texto) {
  const cola = COLA.exec(texto);
  const cuerpo = cola && texto.slice(0, cola.index).replace(/[ *\n]+/g, "") ? texto.slice(0, cola.index) : texto;
  let t = doblar(quitarNotas(cuerpo)).trim();
  // «XIII.- (Se deroga)»: el rótulo de la fracción puede llevar punto y guion.
  if (t.length < 80) t = t.replace(/^(?:[a-z]{1,6}[.)]|[ivxlc]+\.)\s*(?:[-–]\s*)?/u, "");
  t = t.replace(VINETA, "").replace(NUMERAL, "");
  if (t.length < 60 && /^[([]*(?:se deroga|derogad)/.test(t)) return true;
  if (DEROGADO_ERRATA.test(t)) return true;
  if (!t.replace(/[ .…-]+/gu, "")) {
    // Sólo quedan notas: «*Artículo reformado POG 05-07-1997 y derogado 01-06-2016*».
    const ultima = (lasNotas(texto).pop() ?? "").replace(/^[* ]+|[* ]+$/g, "");
    return ultima !== "" && !DEROGADO_PARTE.test(ultima) && (NOTA_DEROGADO.test(ultima) || DEROGADO_INICIO.test(ultima));
  }
  const parrafos = cuerpo.replace(EDICION, "").split("\n").map((ln) => ln.trim()).filter((ln) => ln && !NOTA.test(ln));
  if (!parrafos.length) return false;
  parrafos[0] = parrafos[0].replace(VINETA, "");
  t = doblar(normalizarEspacios(parrafos.join(" ")));
  if (t.length < 900 && t.includes("derogad") && !t.replace(SOLO_DEROGADO, "")) return true;
  const m = DEROGADO_INICIO.exec(t);
  // «Causas de divorcio necesario» y, en la línea siguiente, «Derogado».
  if (!m && (parrafos.length === 2 || parrafos.length === 3) && parrafos[0].length < 130 && /^\p{L}[^\d:;]*[\p{L}\p{N}]$/u.test(parrafos[0]) &&
    SOLA.test(doblar(parrafos[1])) && esTitulo(parrafos.slice(2).join(" "))) return true;
  if (!m) return (t.length < 230 && ultimaNotaDeroga(texto) && ROTULO.test(t)) || ROTULOS.test(t);
  if (DEROGADO_PARTE.test(t)) return false;
  if (ultimaNotaDeroga(texto)) return true;
  const resto = t.slice(m[0].length);
  // No cuentan los párrafos que son sólo el decreto u otro artículo derogado.
  const sigue = parrafos.slice(1).filter((ln) => !ACCESORIO.test(doblar(ln))).join(" ");
  const primero = normalizarEspacios(parrafos[0]);
  if ("([".includes(t[0]) && !")]".includes(m[0][m[0].length - 1])) {
    const cierre = resto.indexOf(t[0] === "(" ? ")" : "]");
    if (cierre < 0) return t.length < 300 && esTitulo(sigue) && DECRETO.test(resto);
    if (cierre >= 300) return false;
    return esTitulo(`${primero.slice(m[0].length + cierre + 1)} ${sigue}`.trim());
  }
  if (parrafos[0].length >= 500 || !esTitulo(sigue)) return false;
  return DECRETO.test(resto) || (parrafos.length > 1 && !primero.slice(m[0].length).replace(/[ .)\]]+/g, ""));
}

// Una nota dice que el artículo se derogó, pero el archivo conserva texto que parece vigente.
export function derogacionDudosa(texto) {
  if (estaDerogado(texto) || doblar(texto).includes("inconstitucionalidad notificada")) return false;
  const t = doblar(quitarNotas(texto)).replace(VINETA, "");
  const m = DEROGADO_INICIO.exec(t);
  if (m && !DEROGADO_PARTE.test(t) && !/^\s+(?:las?|los|el|tod[oa]s?)(?![\p{L}\p{N}_])/u.test(t.slice(m[0].length))) return true;
  return doblar(texto).includes("presente articulo fue derogado") || ultimaNotaDeroga(texto);
}

// Fecha del decreto que derogó, según la nota de la Cámara («Derogado DOF 01-05-2019»).
function derogadoDof(texto) {
  const fechas = [...texto.matchAll(/derogad[oa]s?\s+DOF\s+(\d{2})-(\d{2})-(\d{4})/giu)].map((m) => `${m[3]}-${m[2]}-${m[1]}`);
  return fechas.length ? fechas.sort()[fechas.length - 1] : null;
}

// Lo que dicen las notas sobre una invalidez declarada por la Suprema Corte (ver articulos.py).
const FECHA_NOTA = /(?:(\d{2})-(\d{2})-(\d{4})|(\d{1,2})o? de ([a-z]+) (?:de|del) (\d{4}))(?!\d)/gu;
const INVALIDO_TODO = rx(String.raw`declaro la invalidez (?:por extension )?(?:de|del) (?:este|presente) articulo\s*(?:,|\.|y\b)|^\W*articulo (?:adicionado [^.]*\. )?declarado invalido\b`);
const INVALIDO = rx(String.raw`\binvalid(?:ez|[oa]s?)\b`);
const REFORMADO = rx(String.raw`\b(?:reformad|derogad)[oa]`);
const CAMBIADO = rx(String.raw`\b(?:reformad|adicionad)[oa]`);

function fechasDe(nota) {
  const salida = [];
  for (const m of nota.matchAll(FECHA_NOTA)) {
    if (m[1]) salida.push(`${m[3]}-${m[2]}-${m[1]}`);
    else {
      const mes = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"].indexOf(m[5]);
      if (mes >= 0) salida.push(`${m[6]}-${String(mes + 1).padStart(2, "0")}-${m[4].padStart(2, "0")}`);
    }
  }
  return salida;
}

export function invalidez(texto) {
  const partes = [];
  const todas = texto.split("\n").map((ln) => ln.trim()).filter((ln) => ln.startsWith("*")).map(doblar);
  for (const nota of todas) {
    const donde = INVALIDO.exec(nota);
    if (!donde || nota.includes("recupera su vigencia")) continue;
    const fechas = fechasDe(nota.slice(1, 9) !== "nota: el" ? nota.slice(donde.index) : nota).sort();
    const desde = fechas[0] ?? "";
    const entero = INVALIDO_TODO.exec(nota);
    let completo = Boolean(entero) && !["porcion normativa", "parcial", "suprimido"].some((x) => nota.includes(x))
      && !REFORMADO.test(nota.slice(entero.index + entero[0].length));
    if (completo) {
      // Una reforma posterior a la sentencia trae un texto nuevo.
      const reformas = todas.filter((otra) => otra !== nota && CAMBIADO.test(otra)).flatMap(fechasDe);
      completo = Boolean(desde) && !reformas.some((f) => f > desde);
    }
    partes.push([completo ? "todo" : "parte", desde]);
  }
  return partes.find((p) => p[0] === "todo") ?? partes[0] ?? null;
}

// «Se deroga.» en la primera línea de la fracción, aunque el artículo cierre con otro párrafo.
export function unidadDerogada(texto) {
  if (estaDerogado(texto)) return true;
  const [primera, ...resto] = texto.trim().split("\n");
  const sigue = resto.map((ln) => ln.trim()).find((ln) => ln) ?? "";
  return estaDerogado(primera) && !INCISO.test(sigue);
}

const FRACCION = /^(?:\[(?=[IVXLC]+\.-))?([IVXLC]+)(\s+(?:[Bb]is|BIS|[Tt]er|TER|[Qq]u[aá]ter|QU[AÁ]TER|(?:[Qq]uinqu|[Ss]ex|[Ss]ept|[Oo]ct|[Nn]on)ies)(?:\s+\d)?|-[A-ZÑ])?(?:\s*\)?\s*\.(?:-)?|\s?-)\s*(.*)$/;
const INCISO = /^(?:[IVXLC]+\.\s+)?([a-zñ])[.)](?:\.?-|\.)?\s+(.*)$/;
const INCISO_MAYUSCULA = /^(?:[IVXLC]+\.\s+)?([A-ZÑ])\)(?:\.?-|\.)?\s+(.*)$/;
const APARTADO = /^([A-Z])[.)]\s+(.*)$/;
const LETRAS = "abcdefghijklmnñopqrstuvwxyz";

export function apartado(texto, letra) {
  letra = letra.toUpperCase();
  const siguiente = String.fromCharCode(letra.charCodeAt(0) + 1);
  const lineas = texto.split("\n");
  let inicio = null;
  for (let i = 0; i < lineas.length; i++) {
    const m = APARTADO.exec(lineas[i].trim());
    if (!m) continue;
    if (inicio === null && m[1] === letra) inicio = i;
    else if (inicio !== null && m[1] === siguiente) return lineas.slice(inicio, i).join("\n");
  }
  return inicio !== null ? lineas.slice(inicio).join("\n") : null;
}

export function fracciones(texto) {
  const salida = new Map();
  let esperado = 1;
  let actual = null;
  for (const ln of texto.split("\n")) {
    const m = FRACCION.exec(ln.trim());
    if (m) {
      const valor = romanoAEntero(m[1]);
      if (valor !== null && valor >= esperado && valor <= esperado + 1 && !m[2]) {
        actual = m[1].toLowerCase();
        salida.set(actual, [ln]);
        esperado = valor + 1;
        continue;
      }
      if (valor === esperado - 1 && m[2] && actual) {
        actual = `${m[1].toLowerCase()}-${doblar(m[2].replace(/^[ -]+|[ -]+$/g, ""))}`.replaceAll(" ", "-");
        salida.set(actual, [ln]);
        continue;
      }
    }
    if (actual !== null) salida.get(actual).push(ln);
  }
  const out = new Map();
  for (const [k, v] of salida) out.set(k, v.join("\n").trim());
  return out;
}

// Incisos a), b)... de la primera lista del texto, o A), B)... (LIEPS 2).
export function incisos(texto) {
  const minusculas = leerIncisos(texto, INCISO);
  return minusculas.size ? minusculas : leerIncisos(texto, INCISO_MAYUSCULA);
}

function leerIncisos(texto, patron) {
  const salida = new Map();
  let actual = null;
  for (const ln of texto.split("\n")) {
    const m = patron.exec(ln.trim());
    if (m) {
      const letra = m[1].toLowerCase();
      const pos = LETRAS.indexOf(letra);
      const previo = actual ? LETRAS.indexOf(actual) : -1;
      if (pos === previo + 1 || (pos === previo + 2 && LETRAS[previo + 1] === "ñ")) {
        actual = letra;
        salida.set(actual, [ln]);
        continue;
      }
      if (letra === "a" && actual) break;
    }
    if (actual !== null) salida.get(actual).push(ln);
  }
  const out = new Map();
  for (const [k, v] of salida) out.set(k, v.join("\n").trim());
  return out;
}

// ---------------------------------------------------------------- catálogo

// Las palabras con contenido del nombre, en orden y sin repetir (ver leyes.py).
export function clavePalabras(nombre) {
  const vacias = new Set(CONST.vacias);
  P.SOBRA_g.lastIndex = 0;
  const palabras = doblar(nombre).replace(P.SOBRA_g, "").match(/[a-zñ0-9]+/gu) ?? [];
  return [...new Set(palabras.filter((p) => !vacias.has(p)))].sort((a, b) => (a < b ? -1 : 1)).join(" ");
}

export function crearCatalogo(nombresJson) {
  const nombres = [];
  const abreviaturas = new Map();
  const porSlug = new Map();
  for (const [slug, info] of Object.entries(nombresJson.corpus)) {
    const ley = { nombre: info.titulo ?? info.nombres[0], slug, antes: info.antes ?? null, vigorDesde: info.vigor_desde ?? null, avisos: info.aviso_abreviatura ?? {}, nota: null, decimales: info.decimales ?? false, estatal: info.estatal ?? false };
    porSlug.set(slug, ley);
    for (const n of info.nombres) nombres.push([doblar(n), ley]);
    for (const a of info.abreviaturas) abreviaturas.set(a, ley);
  }
  for (const info of nombresJson.fuera) {
    const ley = { nombre: info.nombres[0], slug: null, antes: null, vigorDesde: null, avisos: {}, nota: info.nota ?? null, ambigua: info.ambigua ?? false };
    for (const n of info.nombres) nombres.push([doblar(n), ley]);
    for (const a of info.abreviaturas) abreviaturas.set(a, ley);
  }
  // Orden estable del más largo al más corto, como sorted() de Python.
  const indexados = nombres.map((par, i) => [par, i]);
  indexados.sort((a, b) => b[0][0].length - a[0][0].length || a[1] - b[1]);
  const ordenados = indexados.map(([par]) => par);
  const escapar = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  // Recortes del texto de cada largo posible, del mayor al menor (ver leyes.py).
  const porTexto = new Map();
  for (const [n, ley] of ordenados) if (!porTexto.has(n)) porTexto.set(n, ley);
  const largos = [...new Set([...porTexto.keys()].map((n) => n.length))].sort((a, b) => b - a);
  const inicios = [...new Set([...porTexto.keys()].map((n) => n.split(" ", 1)[0]))].sort((a, b) => b.length - a.length);
  const inicio = new RegExp(`(?<![a-zñ0-9])(?:${inicios.map(escapar).join("|")})(?![a-zñ0-9])`, "gu");
  const largas = [...abreviaturas.keys()].filter((a) => a.length >= 3).sort((a, b) => b.length - a.length);
  const patronAbrev = new RegExp(`(?<![A-Za-zÁÉÍÓÚÑáéíóúñ0-9])(?:${largas.map(escapar).join("|")})(?![A-Za-zÁÉÍÓÚÑáéíóúñ0-9])`, "gu");
  return {
    nombres: ordenados, abreviaturas, porSlug, patronAbrev,
    // La única ley cuyo nombre tiene las mismas palabras con contenido, en cualquier orden.
    porPalabras(escrito) {
      if (!this.indicePalabras) {
        this.indicePalabras = new Map();
        for (const [nombre, ley] of ordenados) {
          const k = clavePalabras(nombre);
          if (!this.indicePalabras.has(k)) this.indicePalabras.set(k, ley);
          const previa = this.indicePalabras.get(k);
          if (previa !== null && (previa !== ley || !ley.slug)) this.indicePalabras.set(k, null);
        }
      }
      const k = clavePalabras(escrito);
      return k.split(" ").length >= 3 ? this.indicePalabras.get(k) ?? null : null;
    },
    porNombre(doblado, pos) {
      for (const largo of largos) {
        const fin = pos + largo;
        if (fin > doblado.length || (fin < doblado.length && esLetraONumero(doblado[fin]))) continue;
        const ley = porTexto.get(doblado.slice(pos, fin));
        if (ley) return [ley, fin];
      }
      return null;
    },
    // Todos los nombres de ley del texto, sin traslaparse: [inicio, fin, ley].
    menciones(doblado) {
      const salida = [];
      inicio.lastIndex = 0;
      let m;
      while ((m = inicio.exec(doblado))) {
        const l = this.porNombre(doblado, m.index);
        if (l) { salida.push([m.index, l[1], l[0]]); inicio.lastIndex = l[1]; }
      }
      return salida;
    },
  };
}

// --------------------------------------------------------------- extractor

let P = null; // patrones compilados
let CONST = null;

export function configurar(patronesJson) {
  CONST = patronesJson;
  P = {};
  for (const [k, v] of Object.entries(patronesJson.regex)) {
    P[k] = new RegExp(v, "uy"); // pegajosa: equivale a re.match(texto, pos)
    P[k + "_g"] = new RegExp(v, "gu"); // global: finditer / search
  }
  P.PREVIO_d = new RegExp(patronesJson.regex.PREVIO, "uyd"); // con índices de grupos
  P.SUFIJOS = patronesJson.sufijos;
  P.LATINOS = new Set(Object.values(patronesJson.sufijos));
}

function coincide(nombre, texto, pos) {
  const re = P[nombre];
  re.lastIndex = pos;
  const m = re.exec(texto);
  return m;
}

const fin = (m) => m.index + m[0].length;

function valorOrdinal(parte) {
  return CONST.ordinales_fraccion[parte] ?? romanoAEntero(parte);
}

function romanos(texto) {
  const salida = [];
  let rango = false;
  for (let parte of texto.split(/\s*(,|(?<![-\w])(?:y|e|o|a\s+la|a|al)\b)\s*/u)) {
    if (parte === undefined) continue;
    parte = parte.trim();
    if (parte === "a" || parte === "al" || parte.startsWith("a ")) { rango = true; continue; }
    if (!parte || [",", "y", "e", "o"].includes(parte)) continue;
    let bis = "";
    const sufijo = /\s+((?:bis|ter|quater|quinquies|sexies|septies|octies|nonies)(?:\s+\d)?)$/u.exec(parte);
    const letra = sufijo ? null : /-([a-zñ])$/u.exec(parte);
    if (sufijo) { parte = parte.slice(0, sufijo.index); bis = " " + sufijo[1][0].toUpperCase() + sufijo[1].slice(1); }
    else if (letra) { parte = parte.slice(0, letra.index); bis = "-" + letra[1].toUpperCase(); }
    const valor = valorOrdinal(parte);
    if (valor === null || valor === undefined) continue;
    if (rango && salida.length && !bis && !/[ -]/.test(salida[salida.length - 1])) {
      const inicio = romanoAEntero(salida[salida.length - 1].toLowerCase()) || 0;
      if (valor - inicio <= 40) for (let n = inicio + 1; n < valor; n++) salida.push(enteroARomano(n));
    }
    rango = false;
    salida.push(enteroARomano(valor) + bis);
  }
  return salida;
}

function detallesVacios() {
  return { fracciones: [], inciso: null, apartado: null, parrafo: null };
}
const vacio = (d) => !(d.fracciones.length || d.inciso || d.apartado || d.parrafo);
function mezclar(d, otro) {
  if (!d.fracciones.length) d.fracciones = otro.fracciones;
  d.inciso = d.inciso || otro.inciso;
  d.apartado = d.apartado || otro.apartado;
  d.parrafo = d.parrafo || otro.parrafo;
}

function leerDetalles(f, o, pos) {
  const d = detallesVacios();
  let masFracciones = false;
  while (true) {
    let m = coincide("DET_FRACCION", f, pos);
    if (!m && (d.inciso || d.parrafo) && !d.fracciones.length) m = coincide("DET_DE_FRACCION", f, pos);
    let mas = null;
    if (m) {
      const rs = romanos(m[1]);
      if (!rs.length || d.fracciones.length) break;
      d.fracciones = rs;
    } else if ((m = coincide("DET_APARTADO", f, pos))) {
      if (d.apartado) break;
      d.apartado = m[1].toUpperCase();
    } else if ((m = coincide("DET_INCISO", f, pos))) {
      if (d.inciso && !masFracciones) break;
      if (!masFracciones) d.inciso = m[1];
    } else if ((m = coincide("DET_NUMERAL", f, pos))) {
      // «artículo 15, numeral 9»: parte del artículo; no se verifica
    } else if ((m = coincide("DET_PARRAFO", f, pos))) {
      d.parrafo = d.parrafo || o.slice(m.index, fin(m)).replace(/^[ ,]+|[ ,]+$/g, "");
    } else if (
      d.fracciones.length && (d.inciso || d.parrafo)
      && (m = coincide("DET_MAS_FRACCIONES", f, pos)) && (mas = romanos(m[1])).length
    ) {
      // El inciso era sólo de la primera fracción: no se verifica para ninguna.
      for (const x of mas) if (!d.fracciones.includes(x)) d.fracciones.push(x);
      d.inciso = null;
      masFracciones = true;
    } else break;
    pos = fin(m);
  }
  return [d, pos];
}

// Las otras partes del mismo artículo citadas justo antes de `pos` (ver extraer.py).
function unidadesPrevias(f, pos, tope, apartado) {
  const salida = [];
  while (true) {
    const base = Math.max(tope, pos - 160, pos > 0 ? f.lastIndexOf("\n", pos - 1) + 1 : 0);
    const m = buscar(P.PREVIO_LISTA, f.slice(base, pos));
    if (!m) break;
    const inicio = base + m.index;
    const fracciones = romanos(m.groups.fr);
    P.CORTE_g.lastIndex = 0;
    P.ES_DE_ANTES_g.lastIndex = 0;
    if (
      !fracciones.length
      || (tope && !P.CORTE_g.test(f.slice(tope, inicio + 1)))
      || P.ES_DE_ANTES_g.test(f.slice(Math.max(tope, inicio - 30), inicio))
    ) break; // es parte de la cita anterior
    salida.unshift({ fracciones, inciso: m.groups.inc || null, apartado: m.groups.ap ? m.groups.ap.toUpperCase() : apartado, parrafo: null });
    pos = inicio;
  }
  return [salida, pos];
}

// «58-1» es una etiqueta; «14-16» es un rango escrito con guion (ver extraer.py).
function casarEtiqueta(f, pos, punto = false) {
  if (punto) return coincide("ETIQUETA_PUNTO", f, pos);
  const m = coincide("ETIQUETA", f, pos);
  return m && m[3] && parseInt(m[3], 10) >= parseInt(m[1], 10) ? coincide("ETIQUETA_SIN_GUION", f, pos) : m;
}

// «ii», «xiv»: sólo con I, V y X, como numeran los «Bis» que ya no alcanzan.
const esRomanoCorto = (s) => /^[ivx]+$/.test(s) && romanoAEntero(s) !== null;

// doblar(), con las letras sueltas unidas a su número: «2448 D» -> «2448-d».
// «dos mil quinientos cincuenta y cuatro» -> 2554; «noveno» -> 9.
function cardinal(palabras) {
  let total = 0, parcial = 0;
  for (const p of palabras.split(/\s+/u).filter(Boolean)) {
    if (p === "mil") { total += (parcial || 1) * 1000; parcial = 0; }
    else if (p in CONST.ordinales) parcial += CONST.ordinales[p];
    else if (CONST.cientos.includes(p)) parcial += 100 * Math.max(1, CONST.cientos.indexOf(p));
    else if (p !== "y") parcial += CONST.numeros_letra[p] ?? 21; // «veintiún»
  }
  return total + parcial;
}

function enCifras(todo, antes, palabras) {
  const n = cardinal(palabras);
  const cifra = antes.startsWith("fraccion") ? enteroARomano(n).toLowerCase() : String(n);
  // Mismo largo; si no cabe o no es un número de artículo, se queda como está.
  return cifra.length >= palabras.length || !(n > 0 && n < 10000) ? todo : antes + cifra + " ".repeat(palabras.length - cifra.length);
}

export function doblarEtiquetas(texto) {
  const f = doblar(texto).split("");
  for (const m of texto.matchAll(P.LETRA_SUELTA_g)) f[fin(m) - 2] = "-";
  // Mismo largo siempre: las posiciones son las del original.
  return f.join("").replace(P.CON_PALABRAS_g, enCifras).replace(P.MILES_g, " $1$2").replace(P.CON_LETRA_g, (todo, letra) => todo.slice(0, -letra.length) + " ".repeat(letra.length));
}

function etiquetaDe(m) {
  const sufijo = [m[3], m[4], m[5]].filter(Boolean);
  for (const token of (m[6] || "").replaceAll("-", " ").split(/\s+/).filter(Boolean)) {
    if (sufijo.length && (/^\d+$/.test(token) || token.length === 1 || esRomanoCorto(token))) sufijo.push(token);
    else if (token in P.SUFIJOS) sufijo.push(P.SUFIJOS[token]);
    else {
      const mm = /^([a-z]+)(\d)$/.exec(token);
      if (mm && mm[1] in P.SUFIJOS) sufijo.push(P.SUFIJOS[mm[1]], mm[2]);
    }
  }
  const [numero, punto = null, subpunto = null] = m[1].split(".").map((n) => parseInt(n, 10));
  return { numero, sufijo, punto, subpunto };
}

const cabeza = (e) => [e.numero, e.punto, e.subpunto].filter((n) => n != null).join(".");
const clave = (e) => [cabeza(e), ...e.sufijo].join("-");
function textoEtiqueta(e) {
  let s = cabeza(e);
  let previo = s;
  for (const x of e.sufijo) {
    if (/^\d+$/.test(x)) s += (P.LATINOS.has(previo) ? " " : "-") + x;
    else if (!P.LATINOS.has(x)) s += (P.LATINOS.has(previo) && esRomanoCorto(x) ? " " : "-") + x.toUpperCase();
    else s += " " + x[0].toUpperCase() + x.slice(1);
    previo = x;
  }
  return s;
}

function recortarNombre(nombre) {
  const palabras = nombre.replace(/[ ,]+$/, "").split(" ");
  while (palabras.length && (CONST.conectores.includes(palabras[palabras.length - 1]) || !palabras[palabras.length - 1])) palabras.pop();
  return palabras.join(" ").replace(/,+$/, "");
}

function finNombre(o, pos) {
  const m = /^(?:\s+(?:[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ]*|de|del|la|y)(?![\wÁÉÍÓÚÑáéíóúñ]))*/u.exec(o.slice(pos));
  const texto = o.slice(pos, pos + (m ? m[0].length : 0));
  return pos + recortarNombre("x" + texto).length - 1;
}

function porAbreviatura(cat, o, pos) {
  const m = coincide("TOKEN_ABREV", o, pos);
  if (!m) return null;
  const token = m[0];
  for (const c of [token, token.replace(/\.+$/, ""), token.replaceAll(".", "")]) {
    if (cat.abreviaturas.has(c)) return [cat.abreviaturas.get(c), pos + (token.replace(/\.+$/, "").includes(".") ? token.length : c.length), c];
  }
  return null;
}

// «Ley Ganadera para Yucatán»: la ley con las mismas palabras, si sólo hay una.
function porPalabras(f, o, pos, cat) {
  const nombres = [];
  let m = coincide("NOMBRE_GENERICO", o, pos);
  if (m) nombres.push(recortarNombre(m[0]));
  if ((m = coincide("HASTA_ENTIDAD", f, pos))) nombres.push(o.slice(pos, fin(m)));
  for (const nombre of nombres) {
    const ley = nombre ? cat.porPalabras(nombre.replace(/\s+vigente\s+(?=en\s|para\s)/giu, " ")) : null; // «Código Civil vigente en…»
    if (ley) return [["ley", ley, nombre], pos + nombre.length];
  }
  return null;
}

// «art. 87 LFT», «artículo 89, LGSM», «artículo 5, Ley Federal del Trabajo».
function leyPegada(f, o, pos, cat) {
  const m = coincide("LEY_PEGADA", f, pos);
  if (!m) return null;
  const q = fin(m);
  const ab = porAbreviatura(cat, o, q);
  if (ab && ab[2].replaceAll(".", "").length >= 3) return coincide("EN_LISTA", f, ab[1]) ? null : [["ley", ab[0], ab[2]], ab[1]];
  const nombre = o[q] && esMayuscula(o[q]) ? cat.porNombre(f, q) : null;
  if (nombre && f.slice(q, nombre[1]).includes(" ") && !coincide("EN_LISTA", f, nombre[1])) {
    if (coincide("AJENA", f, nombre[1]) || coincide("LOCAL", f, nombre[1])) return null;
    return [["ley", nombre[0], o.slice(q, nombre[1])], nombre[1]];
  }
  return null;
}

const contiene = (nombre, texto) => { P[`${nombre}_g`].lastIndex = 0; return P[`${nombre}_g`].test(texto); };
const enMayusculas = (s) => s === s.toUpperCase() && s !== s.toLowerCase();

// Dónde termina el nombre si sigue después del que se conoce, o null (ver extraer.py).
function nombreSigue(f, o, q, f2) {
  if (enMayusculas(o.slice(q, f2))) return null;
  const renglon = o.indexOf("\n", f2);
  const linea = renglon >= 0 ? o.slice(0, renglon) : o;
  const m = coincide("NOMBRE_GENERICO", linea, q);
  if (!m || fin(m) <= f2) return null;
  const cola = f.slice(f2, fin(m));
  if (contiene("HASTA_ESTADO", cola) && !contiene("INSTITUCION", cola)) return q + recortarNombre(o.slice(q, fin(m))).length;
  if (!coincide("SIGUE_NOMBRE", linea, f2)) return null;
  const corte = /\s+(?:y|e)\s|,/u.exec(o.slice(f2, fin(m)));
  return q + recortarNombre(o.slice(q, corte ? f2 + corte.index : fin(m))).length;
}

function leerLey(f, o, pos, cat) {
  let m;
  if ((m = coincide("LEY_CONSTITUCIONAL", f, pos))) {
    return [["ley", cat.porSlug.get("cpeum"), o.slice(m.index, fin(m)).replace(/^[ ,]+|[ ,]+$/g, "")], fin(m)];
  }
  m = coincide("LEY_DE", f, pos);
  if (!m) return leyPegada(f, o, pos, cat);
  let q = fin(m);
  let mm;
  if ((mm = coincide("LEY_CALIFICADA", f, q))) q = fin(mm);
  if ((mm = coincide("LEY_VIEJA", f, q))) {
    const vieja = cat.porNombre(f, fin(mm));
    if (vieja) return [["abrogada", vieja[0], o.slice(q, vieja[1])], vieja[1]];
  }
  if ((mm = coincide("LEY_ESTA", f, q))) {
    const tipo = f.slice(q, fin(mm)).endsWith("decreto") ? "decreto" : "esta";
    return [[tipo, null, o.slice(q, fin(mm))], fin(mm)];
  }
  let porNombre = cat.porNombre(f, q);
  if ((mm = coincide("LEY_ANTERIOR", f, q))) {
    let despues = null;
    const tramo = f.slice(q, fin(mm));
    for (const s of tramo.matchAll(/\s+/gu)) {
      despues = cat.porNombre(f, q + s.index + s[0].length);
      if (despues) break;
    }
    // «La misma Constitución» no agrega nombre: es la que se venía citando.
    if (!despues || despues[1] <= fin(mm)) return [["anterior", despues && despues[0], o.slice(q, fin(mm))], fin(mm)];
    porNombre = despues;
  }
  if (porNombre) {
    const [ley, f2] = porNombre;
    const mismas = ley.ambigua ? porPalabras(f, o, q, cat) : null;
    if (mismas) return mismas;
    if ((ley.slug && !ley.estatal) || ley.ambigua) {
      const ajena = coincide("NO_AJENA", f, f2) ? null : coincide("AJENA", f, f2);
      const loc = coincide("LOCAL", f, f2);
      const mas = ajena || loc ? null : nombreSigue(f, o, q, f2);
      if (ajena || loc || mas) {
        const otra = porPalabras(f, o, q, cat);
        if (otra && otra[0][1].estatal) return otra;
        const finLocal = mas || finNombre(o, fin(loc || ajena));
        const escrito = o.slice(q, finLocal);
        return [[mas ? "desconocida" : "local", escrito, escrito], finLocal];
      }
    }
    const anio = ley.slug ? coincide("OTRO_ANIO", f, f2) : null;
    if (anio) return [[ley.nombre.includes(anio[1]) ? "ley" : "otro_anio", ley, o.slice(q, fin(anio))], fin(anio)];
    return [["ley", ley, o.slice(q, f2)], f2];
  }
  const ab = porAbreviatura(cat, o, q);
  if (ab) return [["ley", ab[0], ab[2]], ab[1]];
  const otra = porPalabras(f, o, q, cat);
  if (otra) return otra;
  if ((mm = coincide("NOMBRE_GENERICO", o, q))) {
    const nombre = recortarNombre(o.slice(q, fin(mm)));
    if (nombre && ["Norma", "NOM"].includes(nombre.split(" ")[0])) return [["reglamento", nombre, nombre], q + nombre.length];
    if (nombre && nombre.split(" ").length >= 2 && [...nombre.slice(3)].some(esMayuscula)) {
      let tipo = doblar(nombre).startsWith("reglamento") ? "reglamento" : "desconocida";
      P.LOCAL_g.lastIndex = 0;
      if (P.LOCAL_g.test(doblar(nombre))) tipo = "local";
      return [[tipo, nombre, nombre], q + nombre.length];
    }
  }
  if ((mm = coincide("ABREV_DESCONOCIDA", o, q))) return [["abreviatura", mm[0], mm[0]], fin(mm)];
  if ((mm = coincide("LEY_SOLA", f, q))) return [["definida", null, o.slice(q, fin(mm))], fin(mm)];
  return null;
}

// «7.32» sólo es un artículo en las leyes que numeran así (ver extraer.py).
function leerGrupo(f, o, pos, cat) {
  if (/\d\.\d/.test(f.slice(pos, pos + 400))) {
    const g = leerGrupoDe(f, o, pos, cat, true);
    if (g && g.ley && g.ley[0] === "ley" && g.ley[1].decimales && g.items.some((i) => i.etiqueta.punto != null)) return g;
  }
  return leerGrupoDe(f, o, pos, cat);
}

function leerGrupoDe(f, o, pos, cat, punto = false) {
  const items = [];
  const inicio = pos;
  while (true) {
    const m = casarEtiqueta(f, pos, punto);
    if (!m) break;
    const item = { etiqueta: etiquetaDe(m), inicio: m.index, fin: fin(m), detalles: detallesVacios(), rango: false, extra: [], suelta: Boolean(coincide("LETRA_SUELTA", o, m.index)) };
    pos = fin(m);
    [item.detalles, pos] = leerDetalles(f, o, pos);
    items.push(item);
    const r = coincide("RANGO", f, pos);
    if (r) { item.rango = true; pos = fin(r); continue; }
    const s = coincide("SEPARADOR", f, pos);
    if (s && coincide(punto ? "ETIQUETA_PUNTO" : "ETIQUETA", f, fin(s))) { pos = fin(s); continue; }
    break;
  }
  if (!items.length) return null;
  items[items.length - 1].rango = false;
  const d = coincide("DEMAS", f, pos);
  if (d) pos = fin(d);
  if (coincide("NO_ES_LEY", f, pos)) {
    // «del Estatuto Jurídico para los Trabajadores…» sí es una ley, si está en el catálogo.
    const de = coincide("LEY_DE", f, pos);
    if (!(de && cat.porNombre(f, fin(de)))) return null;
  }
  const t = coincide("TRANSITORIO", f, pos);
  const transitorio = Boolean(t);
  if (t) pos = fin(t); // «artículo 14 Transitorio de la Ley ...»: la ley va después
  let ley = leerLey(f, o, pos, cat);
  let finGrupo = items[items.length - 1].fin;
  let fecha = null;
  let abrogada = false;
  let hasta = false;
  let anio = null;
  if (ley) {
    [ley, pos] = ley;
    if (ley[0] === "abrogada") { ley = ["ley", ley[1], ley[2]]; abrogada = true; }
    const ma = ley[0] === "ley" ? coincide("ANIO_LEY", f, pos) : null;
    if (ma && !f.slice(pos - 5, pos).includes(ma[1])) { anio = parseInt(ma[1], 10); pos = fin(ma); }
    const cal = coincide("CALIFICA", f, pos);
    if (cal) {
      abrogada = abrogada || Boolean(cal.groups.abroga);
      hasta = Boolean(cal.groups.hasta);
      fecha = abrogada ? null : fechaCalificada(cal);
      pos = fin(cal);
    }
    finGrupo = pos;
    const [despues, pos2] = leerDetalles(f, o, pos);
    if (!vacio(despues) && items.length === 1) { mezclar(items[0].detalles, despues); finGrupo = pos2; }
  } else {
    finGrupo = pos;
    ley = null;
  }
  return { inicio, fin: finGrupo, items, ley, transitorio, fecha, abrogada, hasta, anio };
}

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

// «treinta y uno» -> 31, «mil novecientos noventa y cinco» -> 1995.
function numeroLetra(texto) {
  let s = texto.replace(/\s+/gu, " ");
  if (/^\d+$/.test(s)) return parseInt(s, 10);
  let base = 0;
  for (const [prefijo, valor] of [["mil novecientos", 1900], ["dos mil", 2000]]) {
    if (s.startsWith(prefijo)) { base = valor; s = s.slice(prefijo.length).trim(); }
  }
  const N = CONST.numeros_letra;
  if (s in N || !s) return base + (N[s] ?? 0);
  const [decena, unidad = ""] = s.split(" y ");
  return base + (N[decena] ?? 0) + (N[unidad] ?? 1);
}

// «vigente hasta el 31 de diciembre de 2013» -> 2013-12-31; sólo el año, fin de año. Un día que
// no existe («31 de noviembre») se toma como el último del mes.
function fechaCalificada(m) {
  const anio = numeroLetra(m.groups.anio);
  if (m.groups.mes && m.groups.dia) {
    const mes = m.groups.mes === "setiembre" ? 9 : MESES.indexOf(m.groups.mes) + 1;
    const dia = Math.max(1, Math.min(numeroLetra(m.groups.dia), new Date(Date.UTC(anio, mes, 0)).getUTCDate()));
    return `${anio}-${String(mes).padStart(2, "0")}-${String(dia).padStart(2, "0")}`;
  }
  return `${anio}-12-31`;
}

const tipoDe = (ley) => (ley.slug ? "corpus" : "fuera");

function encaja(sustantivo, cita) {
  if (!sustantivo) return true;
  const nombre = doblar(cita.ley ? cita.ley.nombre : cita.escrito);
  if (sustantivo === "constitucion") return (cita.ley && cita.ley.slug === "cpeum") || nombre.startsWith("constitucion");
  return nombre.startsWith(sustantivo);
}

const MOTIVOS = {
  local: "Parece una ley o código local, y no es de los que tiene el archivo.",
  reglamento: "No es uno de los reglamentos de leyes federales que tiene el archivo.",
  desconocida: "Ley no reconocida.",
  abreviatura: "Abreviatura no reconocida.",
  otro_anio: "Es la ley de otro año; el archivo sólo tiene la más reciente.",
};

const COMILLAS = { "“": "”", "«": "»" };
const CIERRES = new Set(Object.values(COMILLAS));

// Dónde abre la cita textual que sigue abierta en la línea antes de `pos`.
function comillaAbierta(f, pos) {
  const inicio = f.lastIndexOf("\n", pos - 1) + 1;
  const pila = [];
  for (let i = inicio; i < pos; i++) {
    const c = f[i];
    if (c in COMILLAS) pila.push(i);
    else if (CIERRES.has(c)) {
      if (pila.length && COMILLAS[f[pila[pila.length - 1]]] === c) pila.pop();
    } else if (c === '"') {
      if (pila.length && f[pila[pila.length - 1]] === '"') pila.pop();
      else pila.push(i);
    }
  }
  return pila.length ? pila[0] : null;
}

function crearContexto(omision, menciones, f = "") {
  const historia = [...menciones];
  // «la presente Ley» dentro de comillas: la ley de la que se copió el texto.
  const citada = (pos, escrito) => {
    const abre = comillaAbierta(f, pos);
    if (abre === null) return null;
    const inicio = f.lastIndexOf("\n", abre - 1) + 1;
    const vistas = new Map();
    for (const [fin, c] of historia) {
      if (inicio <= fin && fin <= abre) {
        const nombre = doblar(c.ley ? c.ley.nombre : c.escrito);
        if (!vistas.has(nombre)) vistas.set(nombre, c);
      }
    }
    if (vistas.size === 1) return { ...vistas.values().next().value, escrito };
    if (vistas.size > 1) {
      return { tipo: "desconocida", escrito, ley: null, motivo: `«${escrito}» está dentro de una cita textual y antes se nombran varias leyes; no se sabe de cuál se copió.`, aviso: "" };
    }
    return null;
  };
  const ley = (l, escrito = "", extra = {}) => ({ tipo: tipoDe(l), escrito, ley: l, motivo: "", aviso: "", ...extra });
  return {
    historia,
    resolver(spec, pos, finG) {
      if (!spec) {
        if (omision) return ley(omision);
        return { tipo: "sin_ley", escrito: "", ley: null, motivo: "La cita no dice de qué ley es.", aviso: "" };
      }
      const [tipo, valor, escrito] = spec;
      if (tipo === "ley") {
        const r = ley(valor, escrito, { aviso: valor.avisos[escrito] ?? "" });
        historia.push([finG, r]);
        return r;
      }
      if (tipo === "anterior") {
        const m = /(?<![a-z])(ley|codigo|constitucion)(?![a-z])/u.exec(doblar(escrito));
        const sust = m ? m[1] : null;
        let mejor = null;
        for (const [f2, c] of historia) {
          if (f2 <= pos && encaja(sust, c) && (mejor === null || f2 > mejor[0])) mejor = [f2, c];
        }
        if (mejor) return { ...mejor[1], escrito };
        if (omision) return ley(omision, escrito);
        if (valor) return ley(valor, escrito); // «la citada Constitución», sin otra antes
        return { tipo: "sin_ley", escrito, ley: null, motivo: `«${escrito}» no tiene una ley anterior a la cual referirse.`, aviso: "" };
      }
      if (tipo === "esta") {
        const c = citada(pos, escrito);
        if (c) return c;
      }
      if (tipo === "esta" || tipo === "definida") {
        if (omision) return ley(omision, escrito);
        return { tipo: "sin_ley", escrito, ley: null, motivo: `«${escrito}» depende del documento; indica la ley por omisión para verificarla.`, aviso: "" };
      }
      if (tipo === "decreto") {
        return { tipo: "desconocida", escrito, ley: null, motivo: "Se refiere al propio decreto, no a una ley del archivo.", aviso: "" };
      }
      const r = { tipo: "desconocida", escrito, ley: null, motivo: MOTIVOS[tipo], aviso: "" };
      historia.push([finG, r]);
      return r;
    },
  };
}

function menciones(f, o, cat) {
  const salida = [];
  for (const [inicio, f2, l] of cat.menciones(f)) {
    if (esMayuscula(o[inicio])) salida.push([f2, { tipo: tipoDe(l), escrito: o.slice(inicio, f2), ley: l, motivo: "", aviso: "" }]);
  }
  for (const m of o.matchAll(cat.patronAbrev)) {
    const l = cat.abreviaturas.get(m[0]);
    if (l) salida.push([fin(m), { tipo: tipoDe(l), escrito: m[0], ley: l, motivo: "", aviso: "" }]);
  }
  return salida;
}

// El texto con sus acentos unidos y, si cambió, la posición original de cada letra.
function componer(texto) {
  if (!/[\u0300-\u036f]/.test(texto)) return [texto, null];
  let compuesto = "";
  const posiciones = [];
  for (const m of texto.matchAll(/[^\u0300-\u036f][\u0300-\u036f]*|[\u0300-\u036f]+/gu)) {
    const parte = m[0].normalize("NFC");
    compuesto += parte;
    for (let i = 0; i < parte.length; i++) posiciones.push(m.index);
  }
  return [compuesto, [...posiciones, texto.length]];
}

export function extraer(texto, cat, { leyPorOmision = null } = {}) {
  const [compuesto, posiciones] = componer(texto);
  if (posiciones) {
    // Acentos separados de su letra, como los deja copiar de un PDF en la Mac.
    return extraer(compuesto, cat, { leyPorOmision }).map((c) => {
      const inicio = posiciones[c.inicio], final = posiciones[c.fin];
      return { ...c, inicio, fin: final, texto: texto.slice(inicio, final) };
    });
  }
  let omision = null;
  if (leyPorOmision) omision = cat.porSlug.get(leyPorOmision.toLowerCase()) || cat.abreviaturas.get(leyPorOmision) || null;
  const f = doblarEtiquetas(texto);
  const ctx = crearContexto(omision, menciones(f, texto, cat), f);
  for (const m of f.matchAll(P.ESTATUTOS_g)) {
    const escrito = texto.slice(m.index + 1, fin(m)).replace(/^[ ,]+|[ ,]+$/g, "");
    ctx.historia.push([fin(m), { tipo: "desconocida", escrito, ley: null, motivo: `«${escrito}» no es una ley del archivo.`, aviso: "" }]);
  }
  const grupos = [];
  let ocupado = -1;
  const candidatos = [];
  for (const m of f.matchAll(P.ANCLA_g)) candidatos.push([m.index, fin(m), "ancla"]);
  for (const m of f.matchAll(P.BARE_CONSTITUCIONAL_g)) candidatos.push([m.index, m.index, "bare"]);
  candidatos.sort((a, b) => a[0] - b[0] || a[1] - b[1] || (a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0));

  for (const [inicio, pos, tipo] of candidatos) {
    if (inicio < ocupado) continue;
    let grupo = leerGrupo(f, texto, pos, cat);
    if (!grupo) continue;
    if (contiene("ANCLA_NUMERAL", f.slice(Math.max(0, pos - 12), pos)) && grupo.ley === null) continue; // «el numeral 9 del artículo 15»
    if ((grupo.ley === null || grupo.transitorio || grupo.ley[0] === "decreto") && coincide("ANCLA_PALABRAS", f, inicio)) continue; // «el artículo primero» de un decreto
    if (tipo === "bare" && !(grupo.ley && doblar(grupo.ley[2]).startsWith("constitucional"))) continue;
    if (tipo === "ancla") {
      // «**ARTICULO 2o.-**»: rótulo del propio artículo, no una cita
      const ls = f.lastIndexOf("\n", inicio - 1) + 1;
      if (coincide("ROTULO_ANTES", f.slice(ls, inicio), 0) && coincide("ROTULO_DESPUES", f, grupo.items[0].fin)) continue;
    }
    const previos = detallesVacios();
    let inicioVisible = tipo === "ancla" ? inicio : grupo.inicio;
    if (tipo === "ancla") {
      const base = Math.max(0, inicio - 160);
      const ventana = f.slice(base, inicio);
      const mp = buscar(P.PREVIO_d, ventana);
      if (mp && (mp.groups.fr || mp.groups.inc || mp.groups.ap1 || mp.groups.ap2 || mp.groups.par)) {
        previos.fracciones = mp.groups.fr ? romanos(mp.groups.fr) : [];
        previos.inciso = mp.groups.inc || null;
        previos.apartado = (mp.groups.ap1 || mp.groups.ap2 || "").toUpperCase() || null;
        if (mp.groups.par) {
          const [a, b] = mp.indices.groups.par;
          previos.parrafo = texto.slice(base + a, base + b);
        }
        const resto = ventana.slice(mp.index);
        inicioVisible = base + mp.index + (resto.length - resto.trimStart().length);
        if (mp.groups.fr || mp.groups.par) {
          [grupo.items[0].extra, inicioVisible] = unidadesPrevias(f, inicioVisible, Math.max(ocupado, 0), previos.apartado);
        }
      }
    }
    grupos.push([inicioVisible, grupo, previos]);
    ocupado = grupo.fin;
    while (grupo.ley !== null) {
      const c = coincide("CONTINUA", f, grupo.fin);
      if (!c) break;
      const sig = leerGrupo(f, texto, fin(c), cat);
      if (!sig || sig.ley === null) break;
      grupos.push([sig.inicio, sig, detallesVacios()]);
      ocupado = sig.fin;
      grupo = sig;
    }
  }

  // «La LFT, en su artículo 5»: el posesivo remite a la ley nombrada justo antes.
  for (const [inicioVisible, grupo] of grupos) {
    if (grupo.ley !== null || grupo.transitorio) continue;
    let mejor = null;
    for (const [f2, c] of ctx.historia) {
      if (f2 <= inicioVisible && (mejor === null || f2 > mejor[0])) mejor = [f2, c];
    }
    if (!mejor) continue;
    const [f2, c] = mejor;
    const hueco = f.slice(f2, inicioVisible);
    if (c.ley && !hueco.includes("\n") && coincide("EN_SU", hueco, 0)) grupo.ley = ["ley", c.ley, c.escrito];
  }

  for (let k = grupos.length - 2; k >= 0; k--) {
    const actual = grupos[k][1];
    const sig = grupos[k + 1];
    if (actual.ley === null && sig[1].ley !== null && !actual.transitorio) {
      P.HUECO.lastIndex = 0;
      if (P.HUECO.test(f.slice(actual.fin, sig[0]))) actual.ley = sig[1].ley;
    }
  }

  // Frases de reforma: la ley explícita que cierra la lista vale para los grupos sin ley
  // de la misma línea.
  const NO_EXPLICITA = ["esta", "anterior", "definida", "decreto"];
  grupos.forEach(([, actual], k) => {
    if (actual.ley !== null || actual.transitorio) return;
    const inicioLinea = f.lastIndexOf("\n", actual.inicio - 1) + 1;
    P.REFORMA_g.lastIndex = 0;
    if (!P.REFORMA_g.test(f.slice(inicioLinea, actual.inicio))) return;
    for (const [, sig] of grupos.slice(k + 1)) {
      if (f.slice(actual.fin, sig.inicio).includes("\n")) break;
      if (sig.ley !== null) {
        if (!NO_EXPLICITA.includes(sig.ley[0])) actual.ley = sig.ley;
        break;
      }
    }
  });

  const citas = [];
  for (const [inicioVisible, grupo, previos] of grupos) {
    if (grupo.transitorio && (grupo.ley === null || NO_EXPLICITA.includes(grupo.ley[0]))) continue;
    let ley;
    if (grupo.transitorio) {
      ctx.resolver(grupo.ley, grupo.inicio, grupo.fin); // la ley queda en la historia
      ley = { tipo: "desconocida", escrito: `${grupo.ley[2]} (transitorio)`, ley: null, motivo: "Artículo transitorio: los transitorios no se verifican.", aviso: "" };
    } else if (grupo.abrogada) {
      const escrito = grupo.ley ? grupo.ley[2] : "";
      ley = { tipo: "desconocida", escrito: `${escrito} (abrogada)`, ley: null, motivo: "Se refiere a la ley abrogada; el archivo sólo tiene la ley vigente del mismo nombre.", aviso: "" };
      ctx.historia.push([grupo.fin, ley]);
    } else {
      ley = ctx.resolver(grupo.ley, grupo.inicio, grupo.fin);
    }
    const fragmento = texto.slice(inicioVisible, grupo.fin);
    // «la fracción V del artículo 100 y el artículo 461»: la fracción es del primero.
    P.ANCLA_SINGULAR_g.lastIndex = 0;
    const singular = P.ANCLA_SINGULAR_g.test(f.slice(Math.max(0, grupo.inicio - 16), grupo.inicio));
    grupo.items.forEach((item, i) => {
      const d = { fracciones: [...item.detalles.fracciones], inciso: item.detalles.inciso, apartado: item.detalles.apartado, parrafo: item.detalles.parrafo };
      if (grupo.items.length === 1 || (i === 0 && singular)) mezclar(d, previos);
      else item.extra = [];
      const etiquetas = [[item.etiqueta, false]];
      if (item.rango && i + 1 < grupo.items.length) {
        const a = item.etiqueta, b = grupo.items[i + 1].etiqueta;
        const L = CONST.letras;
        if (a.punto != null || b.punto != null) {
          if (a.numero === b.numero && a.punto != null && b.punto != null && a.subpunto == null && b.subpunto == null && !a.sufijo.length && !b.sufijo.length && b.punto - a.punto > 0 && b.punto - a.punto <= 150) {
            for (let n = a.punto + 1; n < b.punto; n++) etiquetas.push([{ numero: a.numero, sufijo: [], punto: n }, true]);
          }
        } else if (!a.sufijo.length && !b.sufijo.length && b.numero - a.numero > 0 && b.numero - a.numero <= 150) {
          for (let n = a.numero + 1; n < b.numero; n++) etiquetas.push([{ numero: n, sufijo: [] }, true]);
        } else if (a.numero === b.numero && a.sufijo.length === 1 && b.sufijo.length === 1
          && L.includes(a.sufijo[0]) && L.includes(b.sufijo[0]) && L.indexOf(a.sufijo[0]) < L.indexOf(b.sufijo[0])) {
          // «artículos 87-B a 87-Ñ»
          for (const letra of L.slice(L.indexOf(a.sufijo[0]) + 1, L.indexOf(b.sufijo[0]))) {
            etiquetas.push([{ numero: a.numero, sufijo: [letra] }, true]);
          }
        }
      }
      const partes = [...item.extra.map((x) => [item.etiqueta, false, x]), ...etiquetas.map(([et, enRango]) => [et, enRango, d])];
      for (const [et, enRango, det] of partes) {
        for (const fr of det.fracciones.length ? det.fracciones : [null]) {
          citas.push({
            inicio: inicioVisible, fin: grupo.fin, texto: fragmento,
            articulo: clave(et), etiqueta: textoEtiqueta(et), ley,
            fraccion: fr,
            inciso: enRango ? null : det.inciso,
            apartado: enRango ? null : det.apartado,
            parrafo: enRango ? null : det.parrafo,
            enRango,
            fecha: grupo.fecha,
            hasta: grupo.hasta,
            anio: grupo.anio,
            alterna: item.suelta && !enRango && et.sufijo.length ? [cabeza(et), ...et.sufijo.slice(0, -1)].join("-") : null,
          });
        }
      }
    });
  }
  return citas;
}

// re.search() de Python con una expresión pegajosa: la primera posición que coincide.
function buscar(rePegajosa, texto) {
  for (let i = 0; i <= texto.length; i++) {
    rePegajosa.lastIndex = i;
    const m = rePegajosa.exec(texto);
    if (m) return m;
  }
  return null;
}

export function describir(c) {
  const partes = [`art. ${c.etiqueta}`];
  if (c.apartado) partes.push(`apartado ${c.apartado}`);
  if (c.fraccion) partes.push(`fr. ${c.fraccion}`);
  if (c.inciso) partes.push(`inciso ${c.inciso})`);
  return partes.join(", ");
}

// ------------------------------------------------------------- verificador

export const ESTADOS = {
  vigente: "Sin reforma posterior registrada",
  reformado: "Reformado después de la fecha",
  derogado: "Aparece como derogado",
  invalido: "Invalidado por la Suprema Corte",
  no_existe: "No está en el texto consultado",
  no_cubierta: "Fuera del archivo",
  sin_ley: "Ley no identificada",
};

// El artículo está, pero el texto no incluye una reforma ya publicada que pudo cambiarlo.
const FALTA_REFORMA = "Al texto le falta una reforma";
// Avisos que ponen en duda el propio texto: la etiqueta también lo dice. Si hay varios, gana el último.
const DUDAS = [
  ["La Suprema Corte declaró inválid", "Una parte está invalidada"],
  ["El texto del archivo trae más de un artículo", "Hay más de un artículo con ese número"],
  ["Una nota del propio texto dice que el artículo", "Una nota dice que se derogó"],
];

// La etiqueta de un resultado: la suya, si es más precisa que la de su estado.
export const rotuloDe = (r) => r.rotulo ?? ESTADOS[r.estado];

// «Ley de Ingresos de la Federación para el Ejercicio Fiscal de 2027»
const EJERCICIO = /ejercicio\s+fiscal\s+(?:del?\s+)?(?:a[ñn]o\s+)?(20\d\d)/iu;

const REPO_LEYES = "https://github.com/BEG-lag/leyes-mx";

export function dof(fecha) {
  const [a, m, d] = fecha.split("-");
  return `${d}-${m}-${a}`;
}

export function hoyMx() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Mexico_City" }).format(new Date());
}

function textoEn(art, vi) {
  for (const [desde, hasta, ti] of art.t) if (desde <= vi && vi <= hasta) return ti;
  return null;
}

function recortar(texto, cita, apartadoPrimero) {
  let unidad = texto;
  const pasos = apartadoPrimero ? ["apartado", "fraccion"] : ["fraccion", "apartado"];
  for (const paso of pasos) {
    if (paso === "apartado" && cita.apartado) {
      const seg = apartado(unidad, cita.apartado);
      if (seg === null) return [null, `apartado ${cita.apartado}`];
      unidad = seg;
    }
    if (paso === "fraccion" && cita.fraccion) {
      const k = cita.fraccion.toLowerCase().replaceAll(" ", "-");
      const fr = fracciones(unidad);
      if (!fr.has(k)) return [null, `fracción ${cita.fraccion}`];
      unidad = fr.get(k);
    }
  }
  if (cita.inciso) {
    const inc = incisos(unidad);
    if (!inc.has(cita.inciso)) return [null, `inciso ${cita.inciso})`];
    unidad = inc.get(cita.inciso);
  }
  return [unidad, null];
}

function unidadDe(texto, cita) {
  const [u, falta] = recortar(texto, cita, true);
  if (u === null && cita.apartado && cita.fraccion) {
    const [otra] = recortar(texto, cita, false);
    if (otra !== null) return [otra, null];
  }
  return [u, falta];
}

function que(c) {
  if (c.inciso) return `el inciso ${c.inciso})`;
  if (c.fraccion) return `la fracción ${c.fraccion}`;
  if (c.apartado) return `el apartado ${c.apartado}`;
  return "el artículo";
}

function ancla(etiqueta) {
  return etiqueta.trim().toLowerCase().replace(/[^\p{L}\p{N}_\- ]/gu, "").replace(/ /g, "-");
}

function rangoFracciones(texto) {
  const claves = [...fracciones(texto).keys()].filter((k) => !k.includes("-"));
  if (!claves.length) return "no está dividido en fracciones";
  if (claves.length === 1) return `sólo tiene la fracción ${claves[0].toUpperCase()}`;
  return `tiene fracciones ${claves[0].toUpperCase()} a ${claves[claves.length - 1].toUpperCase()}`;
}

// Hay dos verificadores, el federal y el estatal. Cada uno revisa lo suyo y manda al otro
// lo que no le toca, para no dar por inexistente una cita que sólo es de otra clase.
export const esEstatal = (cita) => Boolean(cita.ley.ley?.estatal) || cita.ley.motivo === MOTIVOS.local;

export function leToca(cita, modo) {
  if (modo === "federal") return !esEstatal(cita);
  if (modo === "estatal") return esEstatal(cita) || !cita.ley.ley || Boolean(cita.ley.ley.ambigua);
  return true;
}

export function paraElOtro(cita, modo, fecha) {
  const federal = modo === "federal";
  return {
    ...resultadoVacio(cita, cita.fecha || fecha || hoyMx()),
    estado: "otro",
    estatal: federal,
    rotulo: federal ? (cita.ley.ley ? "Es ley estatal" : "Parece ley estatal") : "Es ley federal",
    motivo: federal
      ? "Este verificador sólo revisa leyes federales. La cita no se verificó: revísala en el de leyes estatales."
      : `Se leyó como ley federal (${cita.ley.ley.nombre}). La cita no se verificó: revísala en el de leyes federales. Si es una ley de un estado, escribe su nombre completo, con el del estado.`,
  };
}

// datos: { ley(slug) -> índice ya cargado }
// Índice de la versión que regía en `fecha`: cuenta la entrada en vigor cuando los
// transitorios la difieren a una fecha fija.
export function versionEn(versiones, fecha) {
  let vi = 0;
  versiones.forEach((v, i) => { if (v.dof <= fecha && (v.vigor ?? "") <= fecha) vi = i; });
  return vi;
}

export function verificar(cita, datos, fecha) {
  const r = verificarSinLimpiar(cita, datos, fecha);
  // El aviso de reformas sin versión propia sobra si versiones posteriores ya
  // confirman el resultado: el artículo no existe en ninguna, o sigue derogado.
  const confirmado = (r.estado === "no_existe" && r.motivo.includes("ninguna versión")) ||
    (r.estado === "derogado" && r.versionFecha !== r.versionVigente && r.textoVigente !== null && estaDerogado(r.textoVigente));
  if (confirmado) r.avisos = r.avisos.filter((a) => !a.startsWith("Entre la versión DOF"));
  const slug = cita.ley.ley && cita.ley.ley.slug;
  const ley = slug ? datos.ley(slug) : null;
  if (r.estado === "vigente" && !r.rotulo) {
    for (const [inicio, rotulo] of DUDAS) if (r.avisos.some((a) => a.startsWith(inicio))) r.rotulo = rotulo;
  }
  if (ley && ley.fuente) comoEstatal(r, ley.fuente, ley.auditoria);
  else if (r.estado === "vigente" && r.avisos.some((a) => a.startsWith("Hay reformas publicadas"))) r.rotulo = FALTA_REFORMA;
  if (ley) recienPublicado(r, ley);
  if (r.estado === "no_cubierta") r.motivo += " La cita no se verificó.";
  return r;
}

const conArticulo = (p) => (/^(?:Suprema|Secretaría|Consejería|Gaceta|Dirección|Legislatura)/.test(p) ? "la " : "el ") + p;

// Si a un texto atrasado le falta una reforma que toca lo citado, y el aviso que lo dice.
function puedeHaberCambiado(r, auditoria) {
  const reformas = auditoria.reformas ?? [];
  if (!reformas.length) {
    if (auditoria.estado === "atrasado" && r.estado === "vigente") r.rotulo = FALTA_REFORMA;
    return auditoria.estado === "atrasado";
  }
  const etiqueta = r.cita.etiqueta;
  const tocan = reformas.filter((x) => x.articulos?.includes(r.cita.articulo));
  for (const x of tocan) {
    const desde = (x.rige ?? "") > r.fecha ? `, desde el ${dof(x.rige)}` : "";
    r.avisos.push(`ATENCIÓN: el decreto ${x.decreto} cambia, agrega o deroga el artículo ${etiqueta}${desde}. Léelo ahí antes de citarlo.`);
  }
  // Sin fecha de entrada en vigor, cuenta la de publicación.
  const rige = tocan.map((x) => x.rige ?? x.publicada).sort()[0] ?? "";
  if (["vigente", "no_existe"].includes(r.estado) && tocan.length) {
    if (rige <= r.fecha) {
      // El texto que rige en esa fecha no está en el archivo: ni vigente ni inexistente.
      r.estado = "no_cubierta";
      r.motivo += " Una reforma ya publicada lo cambia, agrega o deroga, y este texto aún no la incluye.";
      r.rotulo = "Hay una reforma que este texto no incluye";
    } else if (r.estado === "vigente" && rige <= hoyMx()) {
      r.estado = "reformado";
      r.motivo = `Estaba en el texto del ${dof(r.fecha)}, pero una reforma ya publicada lo cambia desde el ${dof(rige)}.`;
    } else if (r.estado === "vigente") {
      r.rotulo = `Una reforma lo cambia el ${dof(rige)}`;
    }
  }
  if (!tocan.length && reformas.every((x) => x.articulos)) {
    r.avisos.push(`${reformas.length === 1 ? "El decreto no menciona" : "Los decretos no mencionan"} el artículo ${etiqueta}.`);
    return false;
  }
  if (r.estado === "vigente" && !tocan.length) r.rotulo = FALTA_REFORMA;
  return true;
}

// Una ley federal nueva, o una reforma que la Cámara de Diputados aún no consolida (ver verificar.py).
function recienPublicado(r, ley) {
  if (!r.versionFecha) return;
  const primera = ley.versiones[0];
  const rige = primera.vigor ?? "";
  if (r.versionFecha === primera.dof && r.fecha < rige) {
    r.avisos.unshift(`La ley se publicó el ${dof(primera.dof)} y entra en vigor el ${dof(rige)}: el ${dof(r.fecha)} todavía no regía.`);
    if (r.estado === "vigente") r.rotulo = `Entra en vigor el ${dof(rige)}`;
  }
  if (ley.nota_vigor && r.versionFecha === primera.dof) r.avisos.push(ley.nota_vigor);
  if (ley.publicador) r.avisos.push(`Texto tomado del ${ley.publicador}: la Cámara de Diputados todavía no publica el suyo.`);
  const reformas = ley.por_consolidar ?? [];
  const tocan = reformas.filter((x) => x.articulos.includes(r.cita.articulo));
  if (tocan.length) {
    r.comentar = puedeHaberCambiado(r, { estado: "atrasado", reformas: tocan });
    r.avisos.push(...tocan.filter((x) => x.nota).map((x) => x.nota));
  } else {
    r.avisos.push(...reformas.map((x) => `El decreto ${x.decreto} reforma esta ley y no menciona el artículo ${r.cita.etiqueta}.`));
  }
}

// Un texto estatal sale en el periódico oficial de su estado, no en el DOF (ver verificar.py).
function comoEstatal(r, fuente, auditoria) {
  const sinDof = (t) => t.replaceAll("versión DOF ", "versión del ").replaceAll("(DOF ", "(");
  r.motivo = sinDof(r.motivo.replace("El archivo de leyes-mx tiene", "El archivo tiene"))
    // Sólo hay una versión de cada texto estatal.
    .replace("en ninguna versión del archivo", "en el texto del archivo")
    .replace(/ya aparecía (derogad[oa]) en la versión más antigua del archivo/, "aparece $1 en el texto del archivo");
  r.avisos = r.avisos.map(sinDof);
  r.avisos.push(
    `Texto estatal consolidado por ${conArticulo(fuente.texto)}, con corte al ${dof(fuente.consultada)}. `
    + "Confirma en el periódico oficial del estado que no haya reformas posteriores.",
    ...auditoria.avisos,
  );
  if (auditoria.estado === "abrogado" && ["vigente", "reformado"].includes(r.estado)) {
    r.estado = "derogado";
    r.motivo = "El ordenamiento completo está abrogado.";
    r.rotulo = "Aparece como abrogado";
  }
  if (auditoria.estado === "invalidado" && ["vigente", "reformado"].includes(r.estado)) {
    r.estado = "invalido";
    r.motivo = "La Suprema Corte declaró inválido el ordenamiento completo.";
  }
  // Un texto atrasado se comenta en Word aunque el artículo exista: pudo cambiar.
  r.comentar = puedeHaberCambiado(r, auditoria) || Boolean(r.comentar);
  r.estatal = true; // sale en el periódico oficial de su estado, no en el DOF
}

// Dos artículos con el mismo número en el original: el que tenga lo citado (ver verificar.py).
function elegirRepetido(ley, art, ti, vi, cita) {
  const tramos = art.r.filter(([a, b]) => a <= vi && vi <= b);
  const vivos = [ti, ...tramos.map((t) => t[2])].filter((t) => !estaDerogado(ley.textos[t]));
  const completos = vivos.filter((t) => unidadDe(ley.textos[t], cita)[0] !== null);
  const elegido = completos[0] ?? vivos[0] ?? ti;
  return [elegido, elegido === ti ? art : { e: art.e, t: tramos.filter((t) => t[2] === elegido) }, vivos.length];
}

const resultadoVacio = (cita, fecha) => ({ cita, estado: "no_cubierta", rotulo: null, motivo: "", avisos: [], fecha, versionFecha: null, versionVigente: null, vigorVigente: null, derogadoDesde: null, derogadoVersion: null, textoFecha: null, textoVigente: null, etiquetaLey: null, enlace: null, sugerencias: [] });

function verificarSinLimpiar(cita, datos, fecha) {
  let f = cita.fecha || fecha || hoyMx();
  const r = resultadoVacio(cita, f);
  const tipo = cita.ley.tipo;
  if (tipo === "sin_ley") { r.estado = "sin_ley"; r.motivo = cita.ley.motivo; return r; }
  if (tipo === "fuera" && cita.ley.ley.ambigua) { r.estado = "sin_ley"; r.motivo = `«${cita.ley.escrito}»: ${cita.ley.ley.nota}`; return r; }
  if (tipo === "fuera") {
    r.motivo = `${cita.ley.ley.nombre}: no está en el archivo.`;
    if (cita.ley.ley.nota) r.motivo += " " + cita.ley.ley.nota;
    return r;
  }
  if (tipo === "desconocida") { r.motivo = `«${cita.ley.escrito}»: ${cita.ley.motivo}`; return r; }
  const slug = cita.ley.ley.slug;
  const ley = datos.ley(slug);
  if (!ley) { r.motivo = `${cita.ley.ley.nombre}: falta en el índice.`; return r; }
  if (cita.ley.aviso) r.avisos.push(cita.ley.aviso);
  if (doblar(cita.ley.escrito).includes("distrito federal") && !doblar(ley.titulo).includes("distrito federal")) {
    r.comentar = true;
    r.avisos.push("La cita dice «Distrito Federal» y el texto es el de la ley actual de la Ciudad de México. Si se refiere a una ley anterior ya abrogada, el artículo puede ser otro.");
  }
  const versiones = ley.versiones.map((v) => v.dof);
  const deCuando = (ley.publicada || versiones[0]).slice(0, 4);
  if (cita.anio && cita.anio < parseInt(deCuando, 10)) {
    r.motivo = `La cita es de la ley de ${cita.anio} y la del archivo es de ${deCuando}: es otra ley con el mismo nombre.`;
    return r;
  }
  if (cita.hasta && versiones.includes(f)) {
    // «vigente hasta el 30 de noviembre de 2012», día en que se publicó la reforma: el anterior.
    const [a, m, d] = f.split("-").map(Number);
    f = new Date(Date.UTC(a, m - 1, d - 1)).toISOString().slice(0, 10);
    r.fecha = f;
  }
  const ultima = versiones.length - 1;
  r.versionVigente = versiones[ultima];
  if ((ley.versiones[ultima].vigor ?? "") > hoyMx()) r.vigorVigente = ley.versiones[ultima].vigor;
  const vdof = (i) => dof(versiones[i]) + (ley.versiones[i].vigor ? ` (en vigor desde el ${dof(ley.versiones[i].vigor)})` : "");
  // Fecha del decreto, si la nota de la Cámara la da y cae en esa versión.
  const desdeCuando = (i, derogado) => {
    let real = derogadoDof(derogado);
    if (real && (real > versiones[i] || (i > 0 && real <= versiones[i - 1]))) real = null;
    r.derogadoVersion = versiones[i];
    r.derogadoDesde = real || (i > 0 ? versiones[i] : null);
    if (real && real !== versiones[i]) return `el DOF ${dof(real)}`;
    return (real ? "el DOF " : "la versión DOF ") + vdof(i);
  };
  const abrev = ley.abreviatura;
  const masculino = ley.titulo.startsWith("Código");
  const deLey = (masculino ? "del " : "de la ") + abrev;
  const laLey = (masculino ? "el " : "la ") + abrev;
  const LaLey = laLey[0].toUpperCase() + laLey.slice(1);
  if (cita.ley.ley.vigorDesde && f < cita.ley.ley.vigorDesde) {
    r.motivo = (`El ${dof(f)} todavía regía la ley anterior del mismo nombre. ` + (cita.ley.ley.antes || "")).trim();
    return r;
  }
  if (f < versiones[0]) {
    r.motivo = `El archivo de leyes-mx tiene ${laLey} desde la versión DOF ${dof(versiones[0])}; no hay texto para el ${dof(f)}.`;
    if (cita.ley.ley.antes) r.motivo += " " + cita.ley.ley.antes;
    return r;
  }
  let publicada = 0;
  versiones.forEach((d, i) => { if (d <= f) publicada = i; });
  const vi = versionEn(ley.versiones, f);
  r.versionFecha = versiones[vi];
  const diferidos = ley.versiones.slice(0, vi + 1)
    .flatMap((v, i) => [...(v.diferidos ?? []), ...(i && v.vigor ? [v] : [])])
    .filter((d) => d.vigor > f);
  if (diferidos.length) r.avisos.push(`El texto usado ya incluye reformas que el ${dof(f)} no estaban en vigor: ${diferidos.map((d) => `DOF ${dof(d.dof)} (en vigor desde el ${dof(d.vigor)})`).join(", ")}.`);
  if (ley.versiones.slice(vi + 1, publicada + 1).some((v) => v.excepciones)) r.avisos.push(`La reforma publicada en el DOF ${dof(versiones[publicada])} difiere su entrada en vigor con excepciones; revisa sus transitorios.`);
  const pendientes = ley.decretos.filter((d) => versiones[publicada] < d && d <= f);
  if (pendientes.length) {
    const lista = pendientes.map(dof).join(", ");
    if (publicada === ultima) r.avisos.push(`Hay reformas publicadas después de la versión más reciente del archivo (DOF ${dof(versiones[ultima])}) que aún no están consolidadas: DOF ${lista}. El texto mostrado no las refleja.`);
    else r.avisos.push(`Entre la versión DOF ${dof(versiones[publicada])} y el ${dof(f)} se publicaron reformas sin versión propia en el archivo (DOF ${lista}). El texto en la fecha puede no reflejarlas.`);
  }
  if (cita.fecha) r.avisos.push(`Se verificó al ${dof(f)} porque la cita indica la ley vigente en esa fecha, no en la fecha del documento.`);
  if (cita.parrafo) r.avisos.push(`El ${cita.parrafo} no se verifica por separado; revisa el texto.`);
  if (cita.enRango) r.avisos.push("Artículo incluido por un rango («artículos X a Y»).");

  let art = ley.articulos[cita.articulo];
  if (!art && cita.alterna && ley.articulos[cita.alterna]) {
    // «artículo 123 A»: no hay un 123-A, pero el 123 tiene un apartado A.
    const letra = cita.articulo.slice(cita.articulo.lastIndexOf("-") + 1).toUpperCase();
    const base = ley.articulos[cita.alterna];
    const ti = textoEn(base, vi);
    if (ti !== null && !cita.apartado && apartado(ley.textos[ti], letra) !== null) {
      const etiqueta = cita.etiqueta.replace(/[\s-]\S+$/u, "");
      r.avisos.push(`No hay artículo ${cita.etiqueta}; se leyó como el artículo ${etiqueta}, apartado ${letra}.`);
      cita = { ...cita, articulo: cita.alterna, etiqueta, apartado: letra };
      r.cita = cita;
      art = base;
    }
  }
  if (!art) {
    r.estado = "no_existe";
    const numero = cita.articulo.split("-")[0];
    r.sugerencias = Object.keys(ley.articulos).filter((k) => k.split("-")[0] === numero && k !== cita.articulo).map((k) => ley.articulos[k].e.replace(/\.$/, "")).slice(0, 6);
    r.motivo = `${LaLey} no tiene artículo ${cita.etiqueta} en ninguna versión del archivo.`;
    if (r.sugerencias.length) r.motivo += " Existen: " + r.sugerencias.join(", ") + ".";
    return r;
  }
  r.etiquetaLey = art.e;
  const notas = art.n ?? []; // avisos propios del artículo (ver verificar.py)
  const tiVig = textoEn(art, ultima);
  if (tiVig !== null) {
    r.textoVigente = ley.textos[tiVig];
    r.enlace = ley.fuente ? ley.fuente.url : `${REPO_LEYES}/blob/${ley.versiones[ultima].commit}/leyes/${slug}.md#${ancla(art.e)}`;
  }
  let ti = textoEn(art, vi);
  if (ti === null) {
    const despues = art.t.filter(([d]) => d > vi).map(([d]) => d);
    if (despues.length) {
      r.estado = "no_existe";
      r.motivo = `El ${dof(f)} ${laLey} no tenía artículo ${cita.etiqueta}: aparece a partir de la versión DOF ${vdof(despues[0])}.`;
    } else {
      const finT = Math.max(...art.t.map(([, h]) => h));
      r.estado = "derogado";
      r.rotulo = "Ya no aparece en el texto";
      r.motivo = `El artículo ${cita.etiqueta} ${deLey} dejó de aparecer en la versión DOF ${dof(versiones[finT + 1])}.`;
    }
    return r;
  }
  if ((art.r ?? []).some(([a, b]) => a <= vi && vi <= b)) {
    const primero = ti;
    let vivos;
    [ti, art, vivos] = elegirRepetido(ley, art, ti, vi, cita);
    if (vivos > 1 || ti !== primero) {
      r.comentar = true;
      r.avisos.push(`El texto del archivo trae más de un artículo con el número ${cita.etiqueta}. Confirma a cuál se refiere la cita.`);
    }
    if (tiVig !== null) r.textoVigente = ley.textos[textoEn(art, ultima) ?? tiVig];
  }
  const texto = ley.textos[ti];
  r.textoFecha = texto;
  const contradicen = notas.find(([clase]) => clase === "contradiccion");
  if (contradicen) {
    r.rotulo = "Las fuentes se contradicen";
    r.motivo = contradicen[2];
    r.comentar = true;
    return r;
  }
  if (estaDerogado(texto)) {
    let desde = vi;
    while (desde > 0) {
      const previo = textoEn(art, desde - 1);
      if (previo === null || !estaDerogado(ley.textos[previo])) break;
      desde--;
    }
    r.estado = "derogado";
    const cuando = desdeCuando(desde, ley.textos[textoEn(art, desde)]);
    r.motivo = desde === 0
      ? `El artículo ${cita.etiqueta} ${deLey} ya aparecía derogado en la versión más antigua del archivo (DOF ${dof(versiones[0])}).`
      : `El artículo ${cita.etiqueta} ${deLey} está derogado (dice «Se deroga») desde ${cuando}.`;
    return r;
  }
  if (derogacionDudosa(texto)) {
    r.comentar = true;
    r.avisos.push(`Una nota del propio texto dice que el artículo ${cita.etiqueta} se derogó, pero el texto sigue ahí. Confírmalo en la fuente oficial antes de citarlo.`);
  }
  const anual = EJERCICIO.exec(ley.titulo);
  if (anual && anual[1] !== f.slice(0, 4)) {
    r.motivo = `Es la ley del ejercicio fiscal ${anual[1]} y se consulta al ${dof(f)}: ${anual[1] > f.slice(0, 4) ? "todavía no rige." : "ese ejercicio ya terminó."}`;
    r.rotulo = "Es de otro ejercicio fiscal";
    r.comentar = true;
    return r;
  }
  const general = ley.vigencia ?? {};
  if (general.estado === "invalida" && (general.desde ?? "") <= f) {
    r.estado = "invalido";
    r.motivo = `La Suprema Corte declaró inválida toda ${laLey}${general.desde ? ` (sentencia notificada el ${dof(general.desde)})` : ""}. El texto se conserva sólo como referencia.`;
    return r;
  }
  if (general.aviso) r.avisos.push(general.aviso);
  const nota = invalidez(texto);
  if (nota && (!nota[1] || nota[1] <= f)) {
    if (nota[0] === "todo") {
      r.estado = "invalido";
      r.motivo = `Según la nota del propio texto, la Suprema Corte declaró inválido el artículo ${cita.etiqueta} ${deLey} (${dof(nota[1])}). Revisa los efectos de la sentencia.`;
      return r;
    }
    r.comentar = true;
    if (!notas.length) r.avisos.push(`La Suprema Corte declaró inválida una parte del artículo ${cita.etiqueta}, según una nota del propio texto. Revisa si es la que citas.`);
  }
  const invalidas = notas.filter(([, desde]) => desde <= f).map((n) => n[2]);
  if (invalidas.length) {
    if (notas.some(([clase]) => clase === "invalidez_total")) {
      r.estado = "invalido";
      r.motivo = invalidas[0];
      return r;
    }
    r.comentar = true;
    r.avisos.push(...invalidas);
  }
  let [unidad, falta] = unidadDe(texto, cita);
  if (unidad === null && cita.inciso && !cita.apartado) {
    // «artículo 123, inciso A), fracción IV»: así se cita a veces el apartado A.
    const otra = { ...cita, apartado: cita.inciso.toUpperCase(), inciso: null };
    const [posible] = unidadDe(texto, otra);
    if (posible !== null) {
      r.avisos.push(`No hay inciso ${cita.inciso}) en esa parte; se leyó como el apartado ${otra.apartado}.`);
      cita = otra;
      r.cita = otra;
      unidad = posible;
    }
  }
  if (unidad === null) {
    r.estado = "no_existe";
    r.motivo = `El artículo ${cita.etiqueta} ${deLey} no tiene ${falta} el ${dof(f)}`;
    if (falta.startsWith("fracción")) {
      const base = cita.apartado ? apartado(texto, cita.apartado) : texto;
      r.motivo += ` (${rangoFracciones(base || texto)})`;
    }
    r.motivo += ".";
    return r;
  }
  if ((cita.fraccion || cita.inciso) && unidadDerogada(unidad)) {
    let desde = vi;
    while (desde > 0) {
      const previo = textoEn(art, desde - 1);
      const u = previo !== null ? unidadDe(ley.textos[previo], cita)[0] : null;
      if (u === null || !unidadDerogada(u)) break;
      desde--;
    }
    r.estado = "derogado";
    const genero = cita.inciso && !cita.fraccion ? "derogado" : "derogada";
    const Que = que(cita)[0].toUpperCase() + que(cita).slice(1);
    const cuando = desdeCuando(desde, unidadDe(ley.textos[textoEn(art, desde)], cita)[0]);
    r.motivo = desde === 0
      ? `${Que} del artículo ${cita.etiqueta} ${deLey} ya aparecía ${genero} en la versión más antigua del archivo (DOF ${dof(versiones[0])}).`
      : `${Que} del artículo ${cita.etiqueta} ${deLey} está ${genero} desde ${cuando}.`;
    return r;
  }
  const base = quitarNotas(unidad);
  for (const [desde, , tj] of art.t) {
    if (desde <= vi || tj === ti) continue;
    const [nueva] = unidadDe(ley.textos[tj], cita);
    if (nueva === null || unidadDerogada(nueva) || estaDerogado(ley.textos[tj])) {
      // En una fracción, sólo su propia nota: las demás son de otras partes del artículo.
      let propia = nueva ?? "";
      if (cita.fraccion || cita.inciso) propia = propia.split("\n").filter((ln) => ln.trim()).slice(0, 2).join("\n");
      const real = derogadoDof(propia);
      const version = ley.versiones[desde];
      const diferida = (version.vigor ?? "") > f || (version.diferidos ?? []).some((d) => d.dof === real && d.vigor > f);
      if (real && versiones[vi] < real && real <= f && !diferida) {
        // La versión del archivo es posterior, pero el decreto ya se había publicado.
        r.estado = "derogado";
        r.derogadoDesde = real;
        r.derogadoVersion = versiones[desde];
        r.motivo = `${que(cita)[0].toUpperCase()}${que(cita).slice(1)} se derogó en el DOF ${dof(real)}, antes del ${dof(f)}. El archivo lo muestra a partir de la versión DOF ${vdof(desde)}.`;
        return r;
      }
      r.estado = "reformado";
      r.motivo = `Estaba en el texto del ${dof(f)}, pero ${que(cita)} se derogó o dejó de aparecer en la versión DOF ${vdof(desde)}.`;
      return r;
    }
    if (quitarNotas(nueva) !== base) {
      r.estado = "reformado";
      r.motivo = `Estaba en el texto del ${dof(f)}, pero ${que(cita)} cambió en la versión DOF ${vdof(desde)}.`;
      return r;
    }
  }
  const ultimoTramo = Math.max(...art.t.map(([, h]) => h));
  if (ultimoTramo < ultima) {
    r.estado = "reformado";
    r.motivo = `Estaba en el texto del ${dof(f)}, pero el artículo dejó de aparecer en la versión DOF ${vdof(ultimoTramo + 1)}.`;
    return r;
  }
  r.estado = "vigente";
  r.motivo = vi === ultima
    ? `Está en la versión más reciente del archivo (DOF ${dof(versiones[ultima])}).`
    : `Está en el texto del ${dof(f)} (versión DOF ${dof(versiones[vi])}) y no se registra cambio hasta la versión más reciente (DOF ${dof(versiones[ultima])}).`;
  return r;
}

// ------------------------------------------------------------------ tesis
//
// Port de src/verifica_citas/tesis.py: claves de tesis, registro digital y enlace
// a la ficha del SJF. Sólo revisa el formato; no comprueba que la tesis exista.

export const URL_SJF = "https://sjf2.scjn.gob.mx/detalle/tesis/";

export const ESTADOS_TESIS = {
  enlazada: "Con registro digital",
  sin_registro: "Sin registro digital",
  registro_invalido: "Registro no válido",
};

const ORGANOS_SCJN = { P: "Pleno de la SCJN", "1a": "Primera Sala de la SCJN", "2a": "Segunda Sala de la SCJN" };

function normalTesis(texto) {
  // Misma longitud: «4º.» → «4o.», «1ª.» → «1a.».
  return texto.replace(/[º°]/g, "o").replace(/ª/g, "a").replace(/[   ]/g, " ");
}

function anioClave(t) {
  return t.length === 2 ? 1900 + Number(t) : Number(t);
}

function clavesTesis(n) {
  const vistas = [];
  for (const m of n.matchAll(P.TESIS_SCJN_g)) {
    const g = m.groups;
    const jur = g.jnum !== undefined;
    vistas.push({
      inicio: m.index, fin: m.index + m[0].length, clave: m[0],
      organo: ORGANOS_SCJN[g.org], tipo: jur ? "jurisprudencia" : "aislada",
      epoca: g.epoca !== undefined ? Number(g.epoca) : null,
      anio: anioClave(jur ? g.janio : g.ranio),
    });
  }
  for (const m of n.matchAll(P.TESIS_TCC_g)) {
    const g = m.groups;
    if (g.j === undefined && g.epoca === undefined) continue;
    const org = g.org;
    const organo = org.startsWith("PC.") ? "Pleno de Circuito"
      : org.startsWith("PR.") ? "Pleno Regional"
      : org.startsWith("(") ? "Tribunal Colegiado auxiliar"
      : "Tribunal Colegiado de Circuito";
    vistas.push({
      inicio: m.index, fin: m.index + m[0].length, clave: m[0], organo,
      tipo: g.j !== undefined ? "jurisprudencia" : "aislada",
      epoca: g.epoca !== undefined ? Number(g.epoca) : null, anio: null,
    });
  }
  vistas.sort((a, b) => a.inicio - b.inicio || b.fin - a.fin);
  const salida = [];
  for (const c of vistas) {
    if (salida.length && c.inicio < salida[salida.length - 1].fin) continue;
    salida.push(c);
  }
  return salida;
}

function registrosTesis(f) {
  return [...f.matchAll(P.TESIS_REGISTRO_g)].map((m) => [
    m.index, m.index + m[0].length, m.groups.num.replace(/[.,]/g, ""), m.groups.dig !== undefined,
  ]);
}

function conContexto(f, inicio, fin) {
  const k = CONST.tesis;
  const re = new RegExp(P.TESIS_CONTEXTO_g.source, "u");
  return re.test(f.slice(Math.max(0, inicio - k.contexto_antes), inicio)) || re.test(f.slice(fin, fin + k.contexto_despues));
}

function emparejar(claves, registros) {
  const k = CONST.tesis;
  const items = [
    ...claves.map((c, i) => [c.inicio, c.fin, "c", i]),
    ...registros.map((r, i) => [r[0], r[1], "r", i]),
  ].sort((a, b) => a[0] - b[0] || (a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0));
  const pares = [];
  for (let i = 0; i + 1 < items.length; i++) {
    const [a, b] = [items[i], items[i + 1]];
    if (a[2] === b[2]) continue;
    const hueco = b[0] - a[1];
    const limite = a[2] === "c" ? k.distancia_clave_registro : k.distancia_registro_clave;
    if (hueco >= 0 && hueco <= limite) pares.push([hueco, a, b]);
  }
  pares.sort((p, q) => p[0] - q[0] || p[1][0] - q[1][0]);
  const usados = new Set();
  const salida = new Map();
  for (const [, a, b] of pares) {
    const ka = a[2] + a[3], kb = b[2] + b[3];
    if (usados.has(ka) || usados.has(kb)) continue;
    usados.add(ka); usados.add(kb);
    const [c, r] = a[2] === "c" ? [a, b] : [b, a];
    salida.set(c[3], r[3]);
  }
  return salida;
}

function revisarTesis(c, f) {
  if (c.registro === null) {
    c.estado = "sin_registro";
    c.motivo = "Sin registro digital: agrégalo para que la tesis se pueda abrir directo en el SJF.";
  } else if (c.registro.length < 5 || c.registro.length > 7) {
    c.estado = "registro_invalido";
    c.motivo = `El registro digital ${c.registro} no tiene el formato del SJF (de 5 a 7 dígitos).`;
  } else {
    c.estado = "enlazada";
    c.url = URL_SJF + c.registro;
    c.motivo = `Registro digital ${c.registro}: abre la ficha en el SJF y confirma que la tesis existe y dice lo que se cita.`;
  }
  if (c.clave !== null) {
    const inicioParrafo = f.lastIndexOf("\n", c.inicio - 1) + 1;
    const ventana = f.slice(Math.max(inicioParrafo, c.inicio - CONST.tesis.ventana_tipo), c.inicio);
    let ultimo = null;
    for (const m of ventana.matchAll(P.TESIS_TIPO_g)) ultimo = m;
    if (ultimo) {
      if (ultimo.groups.j !== undefined && c.tipo === "aislada") {
        c.avisos.push(`La clave ${c.clave} es de tesis aislada (no lleva «J»), pero el texto la llama jurisprudencia.`);
      } else if (ultimo.groups.a !== undefined && c.tipo === "jurisprudencia") {
        c.avisos.push(`La clave ${c.clave} es de jurisprudencia (lleva «J»), pero el texto la llama tesis aislada.`);
      }
    }
    if (c.anio !== null && (c.anio < 1917 || c.anio > new Date().getFullYear())) {
      c.avisos.push(`El año de la clave (${c.anio}) no es posible.`);
    }
  }
}

export function describirTesis(c) {
  if (c.clave && c.registro) return `${c.clave} · registro ${c.registro}`;
  if (c.clave) return c.clave;
  return `Registro digital ${c.registro}`;
}

export function extraerTesis(texto) {
  const n = normalTesis(texto);
  const f = doblar(texto);
  const claves = clavesTesis(n);
  const registros = registrosTesis(f);
  const pares = emparejar(claves, registros);
  const usados = new Set(pares.values());
  const vacia = (o) => ({ clave: null, organo: null, tipo: null, epoca: null, anio: null, registro: null,
    inicioRegistro: null, finRegistro: null, estado: "sin_registro", motivo: "", avisos: [], url: null, ...o });
  const citas = claves.map((c, i) => {
    const t = vacia(c);
    if (pares.has(i)) {
      const r = registros[pares.get(i)];
      Object.assign(t, { registro: r[2], inicioRegistro: r[0], finRegistro: r[1] });
    }
    return t;
  });
  registros.forEach(([ini, fin, num, digital], j) => {
    if (usados.has(j) || !(digital || conContexto(f, ini, fin))) return;
    citas.push(vacia({ inicio: ini, fin, registro: num, inicioRegistro: ini, finRegistro: fin }));
  });
  citas.sort((a, b) => a.inicio - b.inicio);
  for (const c of citas) {
    c.texto = texto.slice(c.inicio, c.fin);
    if (c.clave !== null) c.clave = c.texto;
    revisarTesis(c, f);
  }
  return citas;
}
