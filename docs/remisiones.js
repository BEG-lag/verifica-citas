// Página de remisiones rotas: lee data/remisiones.json (lo genera scripts/remisiones_rotas.py).
const $ = (id) => document.getElementById(id);
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const dof = (f) => f.split("-").reverse().join("-");

function ancla(etiqueta) {
  return etiqueta.trim().toLowerCase().replace(/[^\p{L}\p{N}_\- ]/gu, "").replace(/ /g, "-");
}

function tarjeta(r) {
  const estado = r.estado === "no_existe" ? "No existe" : "Derogado";
  const desde = r.derogado_desde ? ` desde la versión DOF ${dof(r.derogado_desde)}` : "";
  const origen = `https://github.com/BEG-lag/leyes-mx/blob/main/leyes/${r.ley}.md#${ancla(r.etiqueta + ".")}`;
  const marca = r.posterior ? `<span class="chip reformado" title="El artículo que remite se escribió o se reformó después de la derogación del destino">⚠ posterior a la derogación</span>` : "";
  return `<li class="cita ${r.estado}">
    <div class="cita-cab"><span class="chip ${r.estado}">${estado}</span><span class="cita-ref">${esc(r.abreviatura)} ${esc(r.etiqueta.replace(/^Art[íi]culo\s+/i, "art. "))} → ${esc(r.cita)} ${esc(r.destino_abreviatura)}</span>${marca}</div>
    <p class="cita-texto">${esc(r.contexto)}</p>
    <p class="motivo">${esc(r.motivo)}</p>
    <p class="nota">El artículo que remite tiene esta redacción desde la versión DOF ${dof(r.texto_desde)}${desde ? "; el destino está " + (r.estado === "no_existe" ? "ausente" : "derogado") + desde : ""}.</p>
    <p><a class="enlace" href="${esc(origen)}" rel="noreferrer">Artículo que remite ↗</a> · <a class="enlace" href="${esc(r.enlace)}" rel="noreferrer">Artículo de destino ↗</a></p>
  </li>`;
}

async function iniciar() {
  const d = await (await fetch("data/remisiones.json", { cache: "no-cache" })).json();
  const leyes = [...new Set(d.remisiones.map((r) => r.abreviatura))];
  const porLey = (a) => d.remisiones.filter((r) => r.abreviatura === a).length;
  $("intro").textContent = `${d.total} remisiones de un artículo vigente a un artículo, fracción o inciso que hoy está derogado o no existe, en ${leyes.length} leyes: ${leyes.map((a) => `${a} (${porLey(a)})`).join(", ")}. Corte: leyes-mx al ${dof(d.leyes_mx.fecha)}.`;
  $("datos-info").textContent = `Generado sobre leyes-mx, commit ${d.leyes_mx.commit.slice(0, 7)} (${dof(d.leyes_mx.fecha)}).`;
  const sel = $("filtro-ley");
  for (const a of leyes) sel.add(new Option(`${a} (${porLey(a)})`, a));
  const pintar = () => {
    const ley = sel.value;
    const post = $("solo-posteriores").checked;
    const filas = d.remisiones.filter((r) => (!ley || r.abreviatura === ley) && (!post || r.posterior));
    $("cuenta").textContent = `${filas.length} de ${d.total} remisiones.`;
    $("remisiones").innerHTML = filas.map(tarjeta).join("");
  };
  sel.addEventListener("change", pintar);
  $("solo-posteriores").addEventListener("change", pintar);
  pintar();
}

iniciar();
