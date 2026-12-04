/* Tablero E3 · Mapa multivariado.
 * Solo lee y muestra las salidas de src/e3/multivariado.py (datos_oro/e3/).
 * No recalcula estadística ni escribe cifras a mano: todo número sale del JSON o de los CSV.
 */
"use strict";

const RUTA_DATOS = "../datos_oro/e3/";
const RUTA_FIGURAS = "../docs/E3/figuras/";

const COMANDOS = [
  "pip install -r requirements-e3.txt",
  "python src/generar_sintetico.py --seed 42",
  "python src/preprocesar_inventario.py --input datos_crudos/inventario_turno_sintetico.csv",
  "python src/e3/multivariado.py",
  "python tablero/servir.py",
];

// Paleta validada para daltonismo (FRONTEND-E3.md §4). No cambiar.
const TURNOS = {
  M: { nombre: "Matutino", forma: "circle", claro: "#257de0", oscuro: "#338ced" },
  V: { nombre: "Vespertino", forma: "square", claro: "#f47230", oscuro: "#e76624" },
  N: { nombre: "Nocturno", forma: "triangle-up", claro: "#00b894", oscuro: "#00a888" },
};
const ORDEN_TURNOS = ["M", "V", "N"];
const FAMILIAS = { medicamento: "Medicamento", material_curacion: "Material de curación" };
const ORDEN_FAMILIAS = ["medicamento", "material_curacion"];

const TEMAS = {
  claro: { superficie: "#ffffff", texto: "#18181b", textoSec: "#71717a", rejilla: "#f0f0f2", cero: "#d4d4d8", centroide: "#18181b", flecha: "#3f3f46" },
  oscuro: { superficie: "#191919", texto: "#f4f4f5", textoSec: "#a1a1aa", rejilla: "#262628", cero: "#46464b", centroide: "#f4f4f5", flecha: "#d4d4d8" },
};
const FUENTE = "Inter, system-ui, -apple-system, Segoe UI, Roboto, sans-serif";

const VISTAS = ["resumen", "mapa", "perfiles", "evidencia"];
const NOMBRE_VISTA = { resumen: "Resumen", mapa: "Mapa", perfiles: "Perfiles", evidencia: "Evidencia" };

const ICONOS = {
  turno: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>',
  familia: '<svg viewBox="0 0 24 24"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/></svg>',
  crisis: '<svg viewBox="0 0 24 24"><path d="M3 17l5.5-5.5 4 4L21 7"/><path d="M15 7h6v6"/></svg>',
  ejes: '<svg viewBox="0 0 24 24"><path d="M4 4v16h16"/><path d="M8 15l3.5-4 3 2.5L19 8"/></svg>',
};

const LLAVE = (f) => [f.insumo_id, f.unidad_id, f.turno, f.anio, f.semana].join("|");

const estado = {
  datos: null,
  vista: null,
  grafico: "mapa",
  filtros: { unidad: "", familia: "", perfil: "" },
};

/* ---------- utilidades ---------- */

const $ = (id) => document.getElementById(id);
const tema = () => (document.documentElement.dataset.tema === "oscuro" ? "oscuro" : "claro");
const sinMovimiento = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

const fmtNum = (v, dec) =>
  Number(v).toLocaleString("es-MX", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const fmtPct = (v, dec = 0) => `${fmtNum(v * 100, dec)}%`;
const fmtP = (p) => (p < 0.001 ? "< 0.001" : fmtNum(p, 3));

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Marca HTML de turno con la misma forma que en el mapa (doble codificación).
function marcaTurno(k) {
  const t = TURNOS[k];
  const forma = t.forma === "circle" ? "border-radius:50%;" : t.forma === "triangle-up" ? "clip-path:polygon(50% 0,100% 100%,0 100%);" : "border-radius:2px;";
  return `<span class="marca-turno" style="background:${t[tema()]};${forma}" aria-hidden="true"></span>`;
}

// Parser CSV con soporte de comillas (RFC 4180 básico).
function parsearCSV(texto) {
  const filas = [];
  let fila = [], campo = "", comillas = false;
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (comillas) {
      if (c === '"' && texto[i + 1] === '"') { campo += '"'; i++; }
      else if (c === '"') comillas = false;
      else campo += c;
    } else if (c === '"') comillas = true;
    else if (c === ",") { fila.push(campo); campo = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && texto[i + 1] === "\n") i++;
      fila.push(campo); filas.push(fila); fila = []; campo = "";
    } else campo += c;
  }
  if (campo !== "" || fila.length) { fila.push(campo); filas.push(fila); }
  const [enc, ...resto] = filas.filter((f) => f.length > 1 || f[0] !== "");
  return resto.map((f) => {
    const o = {};
    enc.forEach((k, j) => {
      const v = f[j];
      o[k] = v !== "" && v !== undefined && !isNaN(v) ? Number(v) : v;
    });
    return o;
  });
}

async function leer(nombre, tipo) {
  const r = await fetch(RUTA_DATOS + nombre, { cache: "no-cache" });
  if (!r.ok) throw new Error(`No se encontró ${RUTA_DATOS}${nombre} (HTTP ${r.status}).`);
  return tipo === "json" ? r.json() : parsearCSV(await r.text());
}

function tabla(columnas, filas) {
  const th = columnas.map((c) => `<th scope="col" class="${c.num ? "num" : ""}">${esc(c.titulo)}</th>`).join("");
  const tr = filas
    .map((f) => `<tr>${columnas.map((c) => `<td class="${c.num ? "num" : ""}">${c.html ? c.valor(f) : esc(c.valor(f))}</td>`).join("")}</tr>`)
    .join("");
  return `<table><thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table>`;
}

// Cuenta de 0 al valor final; con movimiento reducido pinta el valor directo.
function contar(el, final, formato, ms = 1100) {
  if (sinMovimiento()) { el.innerHTML = formato(final); return; }
  const inicio = performance.now();
  const paso = (ahora) => {
    const t = Math.min((ahora - inicio) / ms, 1);
    const suave = 1 - Math.pow(1 - t, 3);
    el.innerHTML = formato(final * suave);
    if (t < 1) requestAnimationFrame(paso);
  };
  requestAnimationFrame(paso);
}

// Llena barras (data-ancho) después de pintar, para que la transición CSS se vea.
function llenarBarras(raiz) {
  requestAnimationFrame(() =>
    requestAnimationFrame(() => raiz.querySelectorAll("[data-ancho]").forEach((b) => (b.style.width = b.dataset.ancho)))
  );
}

/* ---------- carga ---------- */

async function cargar() {
  const [res, puntajes, matriz, varianza, cargas] = await Promise.all([
    leer("resultados_e3.json", "json"),
    leer("pca_puntajes.csv"),
    leer("matriz_multivariada.csv"),
    leer("pca_varianza.csv"),
    leer("pca_cargas.csv"),
  ]);
  const porLlave = new Map(matriz.map((f) => [LLAVE(f), f]));
  const puntos = puntajes.map((p) => ({ ...p, m: porLlave.get(LLAVE(p)) || {} }));
  const etiquetas = res.matriz.etiquetas_variables;
  return { res, puntos, varianza, cargas, etiquetas };
}

/* ---------- vista: resumen ---------- */

function kpis({ res, puntos, varianza }) {
  const ef = res.manova.efectos;
  const crisis = res.clusters.perfiles.find((p) => p.nombre === "crisis de desabasto") || res.clusters.perfiles[0];
  const pc2 = varianza.find((v) => v.componente === "PC2");
  return [
    {
      icono: "turno", etiqueta: "Efecto del turno", valor: ef.turno.eta2_parcial, proporcion: ef.turno.eta2_parcial,
      formato: (v) => fmtPct(v), pie: "de la variación multivariada",
    },
    {
      icono: "familia", etiqueta: "Efecto de la familia", valor: ef.familia.eta2_parcial, proporcion: ef.familia.eta2_parcial,
      formato: (v) => fmtPct(v), pie: `efecto pequeño · unidad sin diferencia (p = ${fmtNum(ef.unidad.pillai_p, 2)})`,
    },
    {
      icono: "crisis", etiqueta: "Perfil de crisis", valor: crisis.n, proporcion: crisis.n / puntos.length,
      formato: (v) => `${fmtNum(v, 0)} <small>de ${fmtNum(puntos.length, 0)}</small>`, pie: "puntos del mapa en crisis de desabasto",
    },
    {
      icono: "ejes", etiqueta: "Información en el mapa", valor: pc2 ? pc2.varianza_acumulada : 0, proporcion: pc2 ? pc2.varianza_acumulada : 0,
      formato: (v) => fmtPct(v), pie: "de la variación, en los ejes PC1 y PC2",
    },
  ];
}

function pintarResumen(d) {
  const lista = kpis(d);
  $("kpis").innerHTML = lista
    .map(
      (k, i) => `<article class="tarjeta kpi" style="--i:${i}">
        <div class="kpi-enc"><span class="kpi-icono">${ICONOS[k.icono]}</span>${esc(k.etiqueta)}</div>
        <p class="kpi-cifra" data-kpi="${i}">${k.formato(k.valor)}</p>
        <p class="kpi-pie">${esc(k.pie)}</p>
        <div class="kpi-barra" aria-hidden="true"><span data-ancho="${(k.proporcion * 100).toFixed(1)}%"></span></div>
      </article>`
    )
    .join("");
  const frases = d.res.frases_cliente;
  $("hallazgos").innerHTML = [1, 2, 3, 4]
    .filter((i) => frases[i])
    .map((i) => `<li><span>${esc(frases[i])}</span></li>`)
    .join("");
  $("mini-leyenda").innerHTML =
    ORDEN_TURNOS.map((k) => `<span>${marcaTurno(k)}${TURNOS[k].nombre}</span>`).join("") +
    `<span>Relleno: medicamento · contorno: material de curación</span>`;
}

function animarResumen() {
  const lista = kpis(estado.datos);
  document.querySelectorAll("[data-kpi]").forEach((el) => {
    const k = lista[Number(el.dataset.kpi)];
    contar(el, k.valor, k.formato);
  });
  document.querySelectorAll("#kpis [data-ancho]").forEach((b) => (b.style.width = "0"));
  llenarBarras($("kpis"));
  pintarMiniMapa();
}

/* ---------- vista: perfiles y ejes ---------- */

function pintarPerfiles({ res, etiquetas }) {
  const cl = res.clusters;
  const medias = cl.medias_variables;
  const comp = cl.composicion.turno;
  $("perfiles").innerHTML = cl.perfiles
    .map((p, i) => {
      const m = medias[p.cluster];
      const c = comp[p.cluster] || {};
      const turnos = ORDEN_TURNOS.map((k) => {
        const n = c[k] || 0;
        return `<div class="turno-fila">
          <span class="turno-nombre">${marcaTurno(k)}${TURNOS[k].nombre}</span>
          <span class="turno-pista"><span data-ancho="${((n / p.n) * 100).toFixed(1)}%" style="background:${TURNOS[k][tema()]}"></span></span>
          <span class="turno-n">${fmtNum(n, 0)}</span>
        </div>`;
      }).join("");
      return `<article class="tarjeta anima" style="--i:${i}">
        <div class="perfil-enc">
          <span class="perfil-num">${p.cluster}</span>
          <div>
            <h2>${esc(p.nombre)}</h2>
            <p class="tarjeta-sub">${fmtNum(p.n, 0)} puntos · ${fmtNum(p.insumo_unidad_semanas, 0)} insumo-unidad-semanas</p>
          </div>
        </div>
        <div class="perfil-datos">
          <div class="dato"><span class="dato-valor">${fmtNum(m.cobertura_mediana_dias, 1)}</span><span class="dato-etiqueta">${esc(etiquetas.cobertura_mediana_dias)}</span></div>
          <div class="dato"><span class="dato-valor">${fmtPct(m.tasa_desabasto)}</span><span class="dato-etiqueta">${esc(etiquetas.tasa_desabasto)}</span></div>
          <div class="dato"><span class="dato-valor">${fmtNum(m.cv_consumo, 2)}</span><span class="dato-etiqueta">${esc(etiquetas.cv_consumo)}</span></div>
        </div>
        <p class="perfil-turnos-titulo">Puntos por turno</p>
        ${turnos}
      </article>`;
    })
    .join("");
}

function pintarEjes({ res, varianza }) {
  const nombres = res.pca.nombres_componentes;
  $("ejes").innerHTML = varianza
    .filter((v) => nombres[v.componente])
    .map(
      (v) => `<div class="eje">
        <span class="eje-id">${esc(v.componente)}</span>
        <div>
          <div class="eje-nombre">${esc(nombres[v.componente].nombre)}</div>
          <div class="eje-barra" aria-hidden="true"><span data-ancho="${(v.varianza_explicada * 100).toFixed(1)}%"></span></div>
          <div class="eje-pct">${fmtPct(v.varianza_explicada)} de la información</div>
        </div>
        <p class="eje-lectura">${esc(nombres[v.componente].lectura)}</p>
      </div>`
    )
    .join("");
}

function animarPerfiles() {
  const vista = $("vista-perfiles");
  vista.querySelectorAll("[data-ancho]").forEach((b) => (b.style.width = "0"));
  llenarBarras(vista);
}

/* ---------- vista: evidencia ---------- */

function pintarEvidencia({ res }) {
  const ef = res.manova.efectos;
  const nombresEf = { turno: "Turno", familia: "Familia", unidad: "Unidad", familia_x_turno: "Familia × turno" };
  $("tabla-manova").innerHTML = tabla(
    [
      { titulo: "Efecto", valor: (k) => nombresEf[k] },
      { titulo: "Pillai", num: true, valor: (k) => fmtNum(ef[k].pillai, 3) },
      { titulo: "p", num: true, valor: (k) => fmtP(ef[k].pillai_p) },
      { titulo: "Wilks", num: true, valor: (k) => fmtNum(ef[k].wilks, 3) },
      { titulo: "p", num: true, valor: (k) => fmtP(ef[k].wilks_p) },
      { titulo: "η² parcial", num: true, valor: (k) => fmtNum(ef[k].eta2_parcial, 3) },
    ],
    Object.keys(nombresEf).filter((k) => ef[k])
  );
  const pm = res.permanova;
  $("tabla-permanova").innerHTML = tabla(
    [
      { titulo: "Factor", valor: (k) => nombresEf[k] },
      { titulo: "pseudo-F", num: true, valor: (k) => fmtNum(pm[k].pseudo_F, 2) },
      { titulo: "R²", num: true, valor: (k) => fmtNum(pm[k].R2, 3) },
      { titulo: "p", num: true, valor: (k) => fmtP(pm[k].p) },
      { titulo: "Permutaciones", num: true, valor: (k) => fmtNum(pm[k].permutaciones, 0) },
    ],
    ["turno", "familia", "unidad"].filter((k) => pm[k])
  );
  const normal = res.normalidad.mardia.normal_multivariada;
  $("nota-supuestos").innerHTML = `<span class="aviso-icono" aria-hidden="true">ⓘ</span><p>${
    normal
      ? "La normalidad multivariada se cumple (Mardia). Aun así confirmamos con PERMANOVA, que no la necesita."
      : "La normalidad multivariada no se cumple (Mardia); por eso usamos Pillai y lo confirmamos con PERMANOVA, que no la necesita. Los dos métodos coinciden."
  }</p>`;
}

/* ---------- textos fijos de la página ---------- */

function pintarTextos({ res, puntos }) {
  $("aviso-sintetico").hidden = !res.es_sintetico;
  $("advertencia-final").textContent = res.frases_cliente[5] || "";
  $("lectura-mapa").textContent = res.frases_cliente[0] || "";
  const sha = ((res.entrada && res.entrada.sha256) || "").slice(0, 10);
  $("version").innerHTML = `
    <dt>Versión</dt><dd title="${esc(res.version)}">${esc(res.version)}</dd>
    <dt>Semilla</dt><dd>${esc(res.semilla)}</dd>
    <dt>Entrada</dt><dd title="sha256 ${esc((res.entrada && res.entrada.sha256) || "")}">${esc(sha)}…</dd>
    <dt>Puntos</dt><dd>${fmtNum(puntos.length, 0)}</dd>
    <p class="version-nota">Solo lee datos_oro/e3/; no recalcula nada.</p>`;
}

/* ---------- filtros ---------- */

function opciones(sel, lista, todas) {
  sel.innerHTML = [`<option value="">${esc(todas)}</option>`, ...lista.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`)].join("");
}

function prepararFiltros({ puntos, res }) {
  const unidades = [...new Set(puntos.map((p) => p.unidad_id))].sort();
  opciones($("f-unidad"), unidades.map((u) => [u, u]), "Ambas unidades");
  opciones($("f-familia"), ORDEN_FAMILIAS.map((f) => [f, FAMILIAS[f]]), "Todas las familias");
  opciones($("f-perfil"), res.clusters.perfiles.map((p) => [p.nombre, `Perfil ${p.cluster} · ${p.nombre}`]), "Todos los perfiles");
  for (const [id, k] of [["f-unidad", "unidad"], ["f-familia", "familia"], ["f-perfil", "perfil"]]) {
    $(id).addEventListener("change", (e) => {
      estado.filtros[k] = e.target.value;
      pintarGrafica(true);
      pintarTablaDatos();
    });
  }
}

function filtrados() {
  const { unidad, familia, perfil } = estado.filtros;
  return estado.datos.puntos.filter(
    (p) => (!unidad || p.unidad_id === unidad) && (!familia || p.familia === familia) && (!perfil || p.perfil === perfil)
  );
}

/* ---------- gráficas ---------- */

function tooltip(p) {
  const m = p.m;
  const e = estado.datos.etiquetas;
  const linea = (k, v) => (v === undefined ? "" : `<br>${esc(e[k])}: ${v}`);
  return (
    `<b>${esc(p.insumo_nombre)}</b>` +
    `<br>Unidad ${esc(p.unidad_id)} · ${TURNOS[p.turno].nombre} · semana ${p.semana}` +
    `<br>Perfil: ${esc(p.perfil)}` +
    linea("cobertura_mediana_dias", m.cobertura_mediana_dias !== undefined ? `${fmtNum(m.cobertura_mediana_dias, 1)} días` : undefined) +
    linea("tasa_desabasto", m.tasa_desabasto !== undefined ? fmtPct(m.tasa_desabasto) : undefined) +
    linea("cv_consumo", m.cv_consumo !== undefined ? fmtNum(m.cv_consumo, 2) : undefined) +
    linea("pacientes_medio", m.pacientes_medio !== undefined ? fmtNum(m.pacientes_medio, 0) : undefined)
  );
}

function tituloEje(comp) {
  const v = estado.datos.varianza.find((x) => x.componente === comp);
  const nombre = v && v.nombre ? `: ${v.nombre}` : "";
  return `${comp} (${v ? fmtPct(v.varianza_explicada) : "?"})${nombre}`;
}

function trazasPuntos(puntos, { tenue = false, tam = 9, conTooltip = true } = {}) {
  const t = TEMAS[tema()];
  const trazas = [];
  for (const k of ORDEN_TURNOS) {
    for (const fam of ORDEN_FAMILIAS) {
      const sub = puntos.filter((p) => p.turno === k && p.familia === fam);
      const color = TURNOS[k][tema()];
      trazas.push({
        type: "scatter",
        mode: "markers",
        name: `${TURNOS[k].nombre} · ${FAMILIAS[fam].toLowerCase()}`,
        legendgroup: k,
        x: sub.map((p) => p.PC1),
        y: sub.map((p) => p.PC2),
        text: conTooltip ? sub.map(tooltip) : undefined,
        hovertemplate: conTooltip ? "%{text}<extra></extra>" : undefined,
        hoverinfo: conTooltip ? undefined : "skip",
        // Traza presente aunque quede vacía: así la leyenda y los colores nunca cambian al filtrar.
        showlegend: true,
        marker: {
          symbol: TURNOS[k].forma,
          size: tam,
          color: fam === "medicamento" ? color : t.superficie,
          opacity: tenue ? 0.4 : 0.85,
          line: { color, width: 1.5 },
        },
      });
    }
  }
  return trazas;
}

function trazaCentroides() {
  const t = TEMAS[tema()];
  const perfiles = estado.datos.res.clusters.perfiles;
  return {
    type: "scatter",
    mode: "markers",
    name: "Centro de cada perfil",
    x: perfiles.map((p) => p.PC1_media),
    y: perfiles.map((p) => p.PC2_media),
    text: perfiles.map((p) => `Perfil ${p.cluster} · ${p.nombre}`),
    hovertemplate: "%{text}<br>Centro del perfil<extra></extra>",
    marker: { symbol: "x-thin", size: 16, line: { color: t.centroide, width: 3 }, color: t.centroide },
  };
}

// Etiqueta directa de cada centroide, desplazada fuera de la nube y con fondo para que se lea.
function anotacionesCentroides(escala = 1, centrar = false) {
  const t = TEMAS[tema()];
  return estado.datos.res.clusters.perfiles.map((p) => ({
    x: p.PC1_media, y: p.PC2_media, xref: "x", yref: "y",
    text: `<b>Perfil ${p.cluster}</b> · ${esc(p.nombre)}`,
    showarrow: true, arrowhead: 0, arrowwidth: 1, arrowcolor: t.centroide,
    // En pantallas angostas la etiqueta va centrada arriba/abajo para no salirse del área.
    ax: centrar ? 0 : (p.PC2_media > 0 ? 70 : 90) * escala,
    ay: centrar ? (p.PC2_media > 0 ? -42 : 56) : (p.PC2_media > 0 ? -30 : 70) * escala,
    xanchor: centrar ? "center" : "left", font: { color: t.texto, size: escala < 1 ? 11.5 : 13, family: FUENTE },
    bgcolor: t.superficie, bordercolor: t.centroide, borderwidth: 1, borderpad: 4,
  }));
}

function anotacionesBiplot() {
  const t = TEMAS[tema()];
  const { cargas, etiquetas } = estado.datos;
  const por = {};
  for (const c of cargas) {
    por[c.variable] = por[c.variable] || { etiqueta: c.etiqueta || etiquetas[c.variable] || c.variable };
    if (c.componente === "PC1") por[c.variable].x = c.correlacion;
    if (c.componente === "PC2") por[c.variable].y = c.correlacion;
  }
  // Escala solo visual: las correlaciones (−1…1) se estiran al tamaño de la nube.
  const base = estado.datos.puntos;
  const alcance = Math.min(
    Math.max(...base.map((p) => Math.abs(p.PC1))),
    Math.max(...base.map((p) => Math.abs(p.PC2)))
  );
  const f = alcance * 0.85;
  const vars = Object.values(por).filter((v) => v.x !== undefined && v.y !== undefined);
  // Agrupa flechas casi paralelas (< 12°) para apilar sus etiquetas y que no se encimen.
  vars.forEach((v) => (v.ang = Math.atan2(v.y, v.x)));
  const grupos = [];
  for (const v of [...vars].sort((a, b) => a.ang - b.ang)) {
    const g = grupos[grupos.length - 1];
    if (g && Math.abs(v.ang - g[g.length - 1].ang) < (12 * Math.PI) / 180) g.push(v);
    else grupos.push([v]);
  }
  for (const g of grupos) {
    g.sort((a, b) => b.y - a.y);
    g.forEach((v, i) => (v.desplazar = (i - (g.length - 1) / 2) * -17));
  }
  const anots = [];
  for (const v of vars) {
    anots.push({
      x: v.x * f, y: v.y * f, ax: 0, ay: 0, axref: "x", ayref: "y", xref: "x", yref: "y",
      showarrow: true, arrowhead: 2, arrowsize: 1, arrowwidth: 2, arrowcolor: t.flecha, text: "",
    });
    const norma = Math.hypot(v.x, v.y) || 1;
    anots.push({
      x: v.x * f + (v.x / norma) * 0.35, y: v.y * f + (v.y / norma) * 0.35, xref: "x", yref: "y",
      yshift: v.desplazar, text: esc(v.etiqueta), showarrow: false, font: { color: t.texto, size: 12, family: FUENTE },
      xanchor: v.x >= 0 ? "left" : "right", yanchor: "middle",
      bgcolor: t.superficie, opacity: 0.95,
    });
  }
  return anots;
}

// Rangos fijos a partir de todos los puntos: los ejes no saltan al filtrar
// y las etiquetas de los centroides no estiran el rango.
function rango(comp, holgura = 0.06) {
  const vals = estado.datos.puntos.map((p) => p[comp]);
  const min = Math.min(...vals), max = Math.max(...vals);
  const pad = (max - min) * holgura;
  return [min - pad, max + pad];
}

function layoutBase() {
  const t = TEMAS[tema()];
  const eje = (comp) => ({
    title: { text: tituloEje(comp), font: { color: t.textoSec, size: 13, family: FUENTE }, standoff: 12 },
    zeroline: true, zerolinecolor: t.cero, zerolinewidth: 1,
    gridcolor: t.rejilla, linecolor: t.rejilla, tickfont: { color: t.textoSec, size: 12 },
  });
  return {
    paper_bgcolor: t.superficie,
    plot_bgcolor: t.superficie,
    font: { family: FUENTE, color: t.texto },
    xaxis: { ...eje("PC1"), range: rango("PC1"), autorange: false },
    yaxis: { ...eje("PC2"), range: rango("PC2"), autorange: false },
    hovermode: "closest",
    hoverlabel: { bgcolor: t.superficie, bordercolor: t.cero, font: { color: t.texto, size: 13, family: FUENTE }, align: "left" },
  };
}

function pintarGrafica(conFundido = false) {
  if (estado.vista !== "mapa") return;
  const puntos = filtrados();
  const biplot = estado.grafico === "biplot";
  const caja = $("grafica");
  $("conteo").textContent = `${fmtNum(puntos.length, 0)} de ${fmtNum(estado.datos.puntos.length, 0)} puntos`;
  $("lectura-mapa").hidden = biplot;
  $("lectura-biplot").hidden = !biplot;
  $("titulo-grafica").textContent = biplot ? "Biplot: qué variable empuja cada eje" : "Mapa PC1–PC2";
  if (!window.Plotly) {
    // Plan B: sin conexión al CDN se muestra la figura estática versionada.
    caja.innerHTML = `<img src="${RUTA_FIGURAS}${biplot ? "biplot" : "mapa_pca"}.png" alt="Figura estática del ${biplot ? "biplot" : "mapa PC1–PC2"}">
      <p class="tarjeta-sub">No se pudo cargar la librería de gráficas interactivas; se muestra la figura estática.</p>`;
    return;
  }
  const angosto = window.innerWidth < 900;
  const t = TEMAS[tema()];
  const layout = {
    ...layoutBase(),
    margin: { l: 60, r: 16, t: angosto ? 110 : 40, b: 52 },
    legend: angosto
      ? { orientation: "h", x: 0, y: 1.02, yanchor: "bottom", title: { text: "Turno · familia " }, font: { color: t.texto, size: 12.5 } }
      : { x: 1.02, y: 1, xanchor: "left", title: { text: "Turno · familia", font: { color: t.textoSec, size: 12.5 } }, font: { color: t.texto, size: 12.5 } },
    annotations: [...(biplot ? anotacionesBiplot() : []), ...anotacionesCentroides(angosto ? 0.6 : 1, angosto)],
  };
  // En el biplot se abre el eje X para que quepan las etiquetas de las flechas.
  if (biplot) layout.xaxis.range = rango("PC1", 0.3);
  const dibujar = () =>
    Plotly.react(caja, [...trazasPuntos(puntos, { tenue: biplot }), trazaCentroides()], layout, {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ["lasso2d", "select2d"],
      toImageButtonOptions: { filename: biplot ? "biplot_e3" : "mapa_e3", scale: 2 },
    });
  if (conFundido && !sinMovimiento()) {
    caja.classList.add("cambiando");
    setTimeout(() => {
      dibujar();
      caja.classList.remove("cambiando");
    }, 160);
  } else dibujar();
}

function pintarMiniMapa() {
  const caja = $("mini-mapa");
  if (!window.Plotly) {
    caja.innerHTML = `<img src="${RUTA_FIGURAS}mapa_pca.png" alt="Figura estática del mapa PC1–PC2" style="width:100%">`;
    return;
  }
  const base = layoutBase();
  base.xaxis.title = { text: "PC1", font: base.xaxis.title.font, standoff: 6 };
  base.yaxis.title = { text: "PC2", font: base.yaxis.title.font, standoff: 6 };
  Plotly.react(
    caja,
    [...trazasPuntos(estado.datos.puntos, { tam: 7, conTooltip: false }), { ...trazaCentroides(), hoverinfo: "skip", hovertemplate: undefined }],
    { ...base, margin: { l: 40, r: 10, t: 6, b: 34 }, showlegend: false, annotations: anotacionesCentroides(0.7) },
    { staticPlot: true, responsive: true }
  );
}

/* ---------- vista de tabla y CSV ---------- */

const COLS_DATOS = [
  { titulo: "Insumo", valor: (p) => p.insumo_nombre, csv: (p) => p.insumo_nombre },
  { titulo: "Unidad", valor: (p) => p.unidad_id, csv: (p) => p.unidad_id },
  { titulo: "Turno", valor: (p) => TURNOS[p.turno].nombre, csv: (p) => TURNOS[p.turno].nombre },
  { titulo: "Familia", valor: (p) => FAMILIAS[p.familia], csv: (p) => FAMILIAS[p.familia] },
  { titulo: "Semana", num: true, valor: (p) => p.semana, csv: (p) => p.semana },
  { titulo: "Perfil", valor: (p) => p.perfil, csv: (p) => p.perfil },
  { titulo: "PC1", num: true, valor: (p) => fmtNum(p.PC1, 2), csv: (p) => p.PC1 },
  { titulo: "PC2", num: true, valor: (p) => fmtNum(p.PC2, 2), csv: (p) => p.PC2 },
  { titulo: "Cobertura (días)", num: true, valor: (p) => fmtNum(p.m.cobertura_mediana_dias, 1), csv: (p) => p.m.cobertura_mediana_dias },
  { titulo: "Desabasto", num: true, valor: (p) => fmtPct(p.m.tasa_desabasto), csv: (p) => p.m.tasa_desabasto },
  { titulo: "Variabilidad (CV)", num: true, valor: (p) => fmtNum(p.m.cv_consumo, 2), csv: (p) => p.m.cv_consumo },
  { titulo: "Pacientes por turno", num: true, valor: (p) => fmtNum(p.m.pacientes_medio, 0), csv: (p) => p.m.pacientes_medio },
];

function pintarTablaDatos() {
  const caja = $("tabla-datos");
  if (caja.hidden) return;
  caja.innerHTML = tabla(COLS_DATOS, filtrados());
}

function descargarCSV() {
  const q = (v) => {
    const s = v === undefined || v === null ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const filas = [COLS_DATOS.map((c) => q(c.titulo)).join(","), ...filtrados().map((p) => COLS_DATOS.map((c) => q(c.csv(p))).join(","))];
  const blob = new Blob(["﻿" + filas.join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "mapa_e3_filtrado.csv";
  a.click();
  URL.revokeObjectURL(a.href);
}

/* ---------- navegación entre vistas ---------- */

function vistaDesdeHash() {
  const v = location.hash.replace(/^#\/?/, "").split("/")[0];
  return VISTAS.includes(v) ? v : "resumen";
}

function mostrarVista(nombre) {
  estado.vista = nombre;
  for (const v of VISTAS) {
    const el = $(`vista-${v}`);
    const activa = v === nombre;
    el.hidden = !activa;
    el.classList.remove("activa");
  }
  const el = $(`vista-${nombre}`);
  // Índice de escalonado para la animación de entrada.
  el.querySelectorAll(":scope > .anima, :scope > .rejilla-2 > .anima, :scope > .tarjeta").forEach((n, i) => n.style.setProperty("--i", i));
  void el.offsetWidth; // reinicia la animación
  el.classList.add("activa");

  document.querySelectorAll(".menu a").forEach((a) => {
    if (a.dataset.vista === nombre) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  $("titulo-vista").textContent = el.dataset.titulo;
  $("sub-vista").textContent = el.dataset.sub;
  $("miga").textContent = `E3 · ${NOMBRE_VISTA[nombre]}`;
  document.title = `${el.dataset.titulo} · E3 · ops-salud-colima`;

  if (nombre === "resumen") animarResumen();
  if (nombre === "mapa") pintarGrafica();
  if (nombre === "perfiles") animarPerfiles();
  window.scrollTo({ top: 0, behavior: sinMovimiento() ? "auto" : "smooth" });
}

/* ---------- interacción general ---------- */

function repintarTodo() {
  pintarResumen(estado.datos);
  pintarPerfiles(estado.datos);
  pintarEjes(estado.datos);
  if (estado.vista === "resumen") { pintarMiniMapa(); llenarBarras($("kpis")); }
  if (estado.vista === "perfiles") llenarBarras($("vista-perfiles"));
  pintarGrafica();
}

function prepararControles() {
  const tabs = { mapa: $("tab-mapa"), biplot: $("tab-biplot") };
  for (const [g, btn] of Object.entries(tabs)) {
    btn.addEventListener("click", () => {
      estado.grafico = g;
      for (const [v, b] of Object.entries(tabs)) b.setAttribute("aria-selected", String(v === g));
      pintarGrafica(true);
    });
  }
  $("btn-tabla").addEventListener("click", (e) => {
    const caja = $("tabla-datos");
    caja.hidden = !caja.hidden;
    const btn = e.currentTarget;
    btn.setAttribute("aria-expanded", String(!caja.hidden));
    btn.querySelector("span").textContent = caja.hidden ? "Ver datos" : "Ocultar datos";
    pintarTablaDatos();
  });
  $("btn-csv").addEventListener("click", descargarCSV);

  const btnTema = $("btn-tema");
  const rotular = () => (btnTema.querySelector("span").textContent = tema() === "oscuro" ? "Modo claro" : "Modo oscuro");
  rotular();
  btnTema.addEventListener("click", () => {
    const nuevo = tema() === "oscuro" ? "claro" : "oscuro";
    document.documentElement.dataset.tema = nuevo;
    localStorage.setItem("tema", nuevo);
    rotular();
    repintarTodo();
  });

  window.addEventListener("hashchange", () => mostrarVista(vistaDesdeHash()));
  let espera;
  window.addEventListener("resize", () => {
    clearTimeout(espera);
    espera = setTimeout(() => pintarGrafica(), 200);
  });
}

function mostrarError(err) {
  const caja = $("error");
  caja.hidden = false;
  caja.innerHTML = `<p><strong>No se pudieron leer las salidas de E3.</strong> ${esc(err.message)}</p>
    <p>Genera los datos desde la raíz del repositorio y abre el tablero con el servidor incluido:</p>
    <pre>${COMANDOS.map(esc).join("\n")}</pre>
    <p class="tarjeta-sub">Si abriste el archivo con doble clic (file://), el navegador bloquea la lectura de los CSV: usa <code>python tablero/servir.py</code>.</p>`;
}

async function iniciar() {
  try {
    estado.datos = await cargar();
  } catch (err) {
    mostrarError(err);
    return;
  }
  const d = estado.datos;
  pintarTextos(d);
  pintarResumen(d);
  pintarPerfiles(d);
  pintarEjes(d);
  pintarEvidencia(d);
  prepararFiltros(d);
  prepararControles();
  // Compatibilidad: ?vista=biplot abre el mapa en modo biplot.
  if (new URLSearchParams(location.search).get("vista") === "biplot") {
    estado.grafico = "biplot";
    $("tab-mapa").setAttribute("aria-selected", "false");
    $("tab-biplot").setAttribute("aria-selected", "true");
    if (!location.hash) history.replaceState(null, "", "#/mapa");
  }
  mostrarVista(vistaDesdeHash());
}

iniciar();
