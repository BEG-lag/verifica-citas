// Página de remisiones rotas: lee data/remisiones.json (lo genera scripts/remisiones_rotas.py).
const $ = (id) => document.getElementById(id);
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const dof = (f) => f.split("-").reverse().join("-");

const HOY = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Mexico_City" }).format(new Date());

function ancla(etiqueta) {
  return etiqueta.trim().toLowerCase().replace(/[^\p{L}\p{N}_\- ]/gu, "").replace(/ /g, "-");
}

function tarjeta(r) {
  const estado = r.estado === "no_existe" ? "No existe" : "Derogado";
  const futura = r.rota_desde && r.rota_desde > HOY;
  const origen = `https://github.com/BEG-lag/leyes-mx/blob/main/leyes/${r.ley}.md#${ancla(r.etiqueta + ".")}`;
  const marca = r.posterior ? `<span class="chip reformado" title="La remisión se escribió en una versión posterior a la que derogó el destino">⚠ posterior a la derogación</span>` : "";
  return `<li class="cita ${r.estado}">
    <div class="cita-cab"><span class="chip ${futura ? "no_cubierta" : r.estado}">${futura ? `Se rompe el ${dof(r.rota_desde)}` : estado}</span><span class="cita-ref">${esc(r.abreviatura)} ${esc(r.etiqueta.replace(/^Art[íi]culo\s+/i, "art. "))} → ${esc(r.cita)} ${esc(r.destino_abreviatura)}</span>${marca}</div>
    <p class="cita-texto">${esc(r.contexto)}</p>
    <p class="motivo">${esc(r.motivo)}</p>
    <p class="nota">El artículo contiene esta remisión desde la versión DOF ${dof(r.escrita_desde)}${r.derogado_desde ? `; el decreto que derogó el destino es del DOF ${dof(r.derogado_desde)}` : ""}${futura ? `, y entra en vigor el ${dof(r.rota_desde)}` : ""}.</p>
    <p><a class="enlace" href="${esc(origen)}" rel="noreferrer">Artículo que remite ↗</a> · <a class="enlace" href="${esc(r.enlace)}" rel="noreferrer">Artículo de destino ↗</a></p>
  </li>`;
}

async function iniciar() {
  const d = await (await fetch("data/remisiones.json", { cache: "no-cache" })).json();
  // Las que se rompen en una fecha futura no cuentan hasta que llega.
  const rotas = d.remisiones.filter((r) => !r.rota_desde || r.rota_desde <= HOY);
  const porVenir = d.remisiones.length - rotas.length;
  const articulos = new Set(rotas.map((r) => `${r.ley} ${r.articulo}`)).size;
  const leyes = [...new Set(d.remisiones.map((r) => r.abreviatura))];
  const leyesRotas = new Set(rotas.map((r) => r.ley)).size;
  const porLey = (a) => d.remisiones.filter((r) => r.abreviatura === a).length;
  $("intro").textContent = `${articulos} artículos vigentes de ${leyesRotas} leyes remiten a un artículo, fracción o inciso que hoy está derogado o no existe (${rotas.length} remisiones).${porVenir ? ` Otras ${porVenir} se rompen cuando entren en vigor reformas ya publicadas.` : ""} Corte: leyes-mx al ${dof(d.leyes_mx.fecha)}.`;
  $("datos-info").textContent = `Generado sobre leyes-mx, commit ${d.leyes_mx.commit.slice(0, 7)} (${dof(d.leyes_mx.fecha)}).`;
  const sel = $("filtro-ley");
  for (const a of leyes) sel.add(new Option(`${a} (${porLey(a)})`, a));
  const pintar = () => {
    const ley = sel.value;
    const post = $("solo-posteriores").checked;
    const filas = d.remisiones.filter((r) => (!ley || r.abreviatura === ley) && (!post || r.posterior));
    $("cuenta").textContent = `${filas.length} de ${d.remisiones.length} remisiones${porVenir ? `, incluidas las que todavía no se rompen` : ""}.`;
    $("remisiones").innerHTML = filas.map(tarjeta).join("");
  };
  sel.addEventListener("change", pintar);
  $("solo-posteriores").addEventListener("change", pintar);
  pintar();
}

iniciar();
