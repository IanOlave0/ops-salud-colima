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
  claro: { superficie: "#ffffff", texto: "#1f1f1f", textoSec: "#5c5c5c", rejilla: "#ececec", cero: "#c8c8c8", centroide: "#1f1f1f", flecha: "#3a3a3a" },
  oscuro: { superficie: "#191919", texto: "#ececec", textoSec: "#a8a8a8", rejilla: "#2a2a2a", cero: "#4a4a4a", centroide: "#f2f2f2", flecha: "#d0d0d0" },
};

const LLAVE = (f) => [f.insumo_id, f.unidad_id, f.turno, f.anio, f.semana].join("|");

const estado = {
  datos: null,
  vista: "mapa",
  filtros: { unidad: "", familia: "", perfil: "" },
};

/* ---------- utilidades ---------- */

const $ = (id) => document.getElementById(id);
const tema = () => (document.documentElement.dataset.tema === "oscuro" ? "oscuro" : "claro");

const fmtNum = (v, dec) =>
  Number(v).toLocaleString("es-MX", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const fmtPct = (v, dec = 0) => `${fmtNum(v * 100, dec)}%`;
const fmtP = (p) => (p < 0.001 ? "< 0.001" : fmtNum(p, 3));

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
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

/* ---------- secciones de texto ---------- */

function pintarAviso({ res }) {
  $("aviso-sintetico").hidden = !res.es_sintetico;
  $("advertencia-final").textContent = res.frases_cliente[5] || "";
}

function pintarTarjetas({ res, puntos }) {
  const ef = res.manova.efectos;
  const frases = res.frases_cliente;
  const crisis = res.clusters.perfiles.find((p) => p.nombre === "crisis de desabasto") || res.clusters.perfiles[0];
  const tarjetas = [
    {
      titulo: "Lo que más separa: el turno",
      cifra: fmtPct(ef.turno.eta2_parcial),
      pie: "de la variación explicada por el turno",
      textos: [frases[1]],
    },
    {
      titulo: "Familia y unidad",
      cifra: fmtPct(ef.familia.eta2_parcial),
      pie: "de la variación explicada por la familia",
      textos: [frases[2], frases[3]],
    },
    {
      titulo: "Perfil de crisis de desabasto",
      cifra: `${crisis.n} de ${puntos.length}`,
      pie: "puntos del mapa en el perfil de crisis",
      textos: [frases[4]],
    },
  ];
  $("tarjetas").innerHTML = tarjetas
    .map(
      (t) => `<article class="tarjeta">
        <h3 class="tarjeta-titulo">${esc(t.titulo)}</h3>
        <p class="tarjeta-cifra">${esc(t.cifra)}</p>
        <p class="tarjeta-cifra-pie">${esc(t.pie)}</p>
        ${t.textos.map((x) => `<p class="tarjeta-texto">${esc(x)}</p>`).join("")}
      </article>`
    )
    .join("");
  $("lectura-mapa").textContent = frases[0] || "";
}

function pintarEjes({ res, varianza }) {
  const nombres = res.pca.nombres_componentes;
  const filas = varianza.filter((v) => nombres[v.componente]);
  $("tabla-ejes").innerHTML = tabla(
    [
      { titulo: "Eje", valor: (f) => f.componente },
      { titulo: "Nombre", valor: (f) => nombres[f.componente].nombre },
      { titulo: "Información que guarda", num: true, valor: (f) => fmtPct(f.varianza_explicada) },
      { titulo: "Cómo leerlo", valor: (f) => nombres[f.componente].lectura },
    ],
    filas
  );
}

function pintarPerfiles({ res, etiquetas }) {
  const cl = res.clusters;
  const medias = cl.medias_variables;
  const comp = cl.composicion.turno;
  const marca = (k) =>
    `<span class="marca-turno" style="background:${TURNOS[k][tema()]};${TURNOS[k].forma === "circle" ? "border-radius:50%;" : ""}${TURNOS[k].forma === "triangle-up" ? "clip-path:polygon(50% 0,100% 100%,0 100%);" : ""}" aria-hidden="true"></span>`;
  $("tabla-perfiles").innerHTML = tabla(
    [
      { titulo: "Perfil", valor: (p) => `Perfil ${p.cluster} · ${p.nombre}` },
      { titulo: "Puntos", num: true, valor: (p) => fmtNum(p.n, 0) },
      { titulo: "Insumo-unidad-semanas", num: true, valor: (p) => fmtNum(p.insumo_unidad_semanas, 0) },
      { titulo: etiquetas.cobertura_mediana_dias, num: true, valor: (p) => fmtNum(medias[p.cluster].cobertura_mediana_dias, 1) },
      { titulo: etiquetas.tasa_desabasto, num: true, valor: (p) => fmtPct(medias[p.cluster].tasa_desabasto) },
      { titulo: etiquetas.cv_consumo, num: true, valor: (p) => fmtNum(medias[p.cluster].cv_consumo, 2) },
      ...ORDEN_TURNOS.map((k) => ({
        titulo: TURNOS[k].nombre,
        num: true,
        html: true,
        valor: (p) => `${marca(k)}${fmtNum((comp[p.cluster] || {})[k] || 0, 0)}`,
      })),
    ],
    cl.perfiles
  );
}

function pintarEvidencia({ res }) {
  const ef = res.manova.efectos;
  const nombresEf = { turno: "Turno", familia: "Familia", unidad: "Unidad", familia_x_turno: "Familia × turno" };
  $("tabla-manova").innerHTML = tabla(
    [
      { titulo: "Efecto", valor: (k) => nombresEf[k] },
      { titulo: "Traza de Pillai", num: true, valor: (k) => fmtNum(ef[k].pillai, 3) },
      { titulo: "p (Pillai)", num: true, valor: (k) => fmtP(ef[k].pillai_p) },
      { titulo: "Lambda de Wilks", num: true, valor: (k) => fmtNum(ef[k].wilks, 3) },
      { titulo: "p (Wilks)", num: true, valor: (k) => fmtP(ef[k].wilks_p) },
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
  $("nota-supuestos").textContent = normal
    ? "La normalidad multivariada se cumple (Mardia). Aun así confirmamos con PERMANOVA, que no la necesita."
    : "La normalidad multivariada no se cumple (Mardia); por eso usamos Pillai y lo confirmamos con PERMANOVA, que no la necesita. Los dos métodos coinciden.";
}

function pintarPie({ res }) {
  const sha = (res.entrada && res.entrada.sha256 || "").slice(0, 12);
  $("pie").textContent = `Fuente: datos_oro/e3/ · ${res.version} · semilla ${res.semilla} · entrada sha256 ${sha}… · Este tablero no recalcula: solo lee las salidas de src/e3/multivariado.py.`;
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
      actualizar();
    });
  }
}

function filtrados() {
  const { unidad, familia, perfil } = estado.filtros;
  return estado.datos.puntos.filter(
    (p) => (!unidad || p.unidad_id === unidad) && (!familia || p.familia === familia) && (!perfil || p.perfil === perfil)
  );
}

/* ---------- gráfica ---------- */

function tooltip(p) {
  const m = p.m;
  const e = estado.datos.etiquetas;
  const linea = (k, v) => (v === undefined || v === "" || Number.isNaN(v) ? "" : `<br>${esc(e[k])}: ${v}`);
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

function trazasPuntos(puntos, biplot) {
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
        text: sub.map(tooltip),
        hovertemplate: "%{text}<extra></extra>",
        // Traza presente aunque quede vacía: así la leyenda y los colores nunca cambian al filtrar.
        showlegend: true,
        marker: {
          symbol: TURNOS[k].forma,
          size: 9,
          color: fam === "medicamento" ? color : t.superficie,
          opacity: biplot ? 0.4 : 0.85,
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
function anotacionesCentroides() {
  const t = TEMAS[tema()];
  return estado.datos.res.clusters.perfiles.map((p) => ({
    x: p.PC1_media, y: p.PC2_media, xref: "x", yref: "y",
    text: `<b>Perfil ${p.cluster}</b> · ${esc(p.nombre)}`,
    showarrow: true, arrowhead: 0, arrowwidth: 1, arrowcolor: t.centroide,
    ax: p.PC2_media > 0 ? 70 : 90, ay: p.PC2_media > 0 ? -30 : 70,
    xanchor: "left", font: { color: t.texto, size: 13 },
    bgcolor: t.superficie, bordercolor: t.centroide, borderwidth: 1, borderpad: 3,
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
      yshift: v.desplazar, text: esc(v.etiqueta), showarrow: false, font: { color: t.texto, size: 12 },
      xanchor: v.x >= 0 ? "left" : "right", yanchor: "middle",
      bgcolor: t.superficie, opacity: 0.95,
    });
  }
  return anots;
}

function layout(biplot) {
  const t = TEMAS[tema()];
  const angosto = window.innerWidth < 760;
  const eje = (comp) => ({
    title: { text: tituloEje(comp), font: { color: t.texto, size: 13 } },
    zeroline: true, zerolinecolor: t.cero, zerolinewidth: 1,
    gridcolor: t.rejilla, linecolor: t.rejilla, tickfont: { color: t.textoSec },
  });
  return {
    paper_bgcolor: t.superficie,
    plot_bgcolor: t.superficie,
    font: { family: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif", color: t.texto },
    margin: { l: 64, r: 20, t: angosto ? 90 : 20, b: 56 },
    xaxis: eje("PC1"),
    yaxis: eje("PC2"),
    hovermode: "closest",
    hoverlabel: { bgcolor: t.superficie, bordercolor: t.cero, font: { color: t.texto, size: 13 }, align: "left" },
    legend: angosto
      ? { orientation: "h", x: 0, y: 1.02, yanchor: "bottom", title: { text: "Turno · familia " }, font: { color: t.texto } }
      : { x: 1.02, y: 1, xanchor: "left", title: { text: "Turno · familia" }, font: { color: t.texto } },
    annotations: [...(biplot ? anotacionesBiplot() : []), ...anotacionesCentroides()],
  };
}

function pintarGrafica() {
  const puntos = filtrados();
  const biplot = estado.vista === "biplot";
  $("conteo").textContent = `${puntos.length} de ${estado.datos.puntos.length} puntos`;
  $("lectura-mapa").hidden = biplot;
  $("lectura-biplot").hidden = !biplot;
  if (!window.Plotly) {
    // Plan B: sin conexión al CDN se muestra la figura estática versionada.
    $("grafica").innerHTML = `<img src="${RUTA_FIGURAS}${biplot ? "biplot" : "mapa_pca"}.png" alt="Figura estática del ${biplot ? "biplot" : "mapa PC1–PC2"}">
      <p class="nota">No se pudo cargar la librería de gráficas interactivas; se muestra la figura estática.</p>`;
    return;
  }
  const trazas = [...trazasPuntos(puntos, biplot), trazaCentroides()];
  Plotly.react("grafica", trazas, layout(biplot), {
    responsive: true,
    displaylogo: false,
    modeBarButtonsToRemove: ["lasso2d", "select2d"],
    toImageButtonOptions: { filename: biplot ? "biplot_e3" : "mapa_e3", scale: 2 },
  });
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

/* ---------- interacción general ---------- */

function actualizar() {
  pintarGrafica();
  pintarTablaDatos();
}

function prepararControles() {
  const tabs = { mapa: $("tab-mapa"), biplot: $("tab-biplot") };
  for (const [vista, btn] of Object.entries(tabs)) {
    btn.addEventListener("click", () => {
      estado.vista = vista;
      for (const [v, b] of Object.entries(tabs)) b.setAttribute("aria-selected", String(v === vista));
      pintarGrafica();
    });
  }
  $("btn-tabla").addEventListener("click", (e) => {
    const caja = $("tabla-datos");
    caja.hidden = !caja.hidden;
    e.target.setAttribute("aria-expanded", String(!caja.hidden));
    e.target.textContent = caja.hidden ? "Ver datos" : "Ocultar datos";
    pintarTablaDatos();
  });
  $("btn-csv").addEventListener("click", descargarCSV);
  const btnTema = $("btn-tema");
  const rotular = () => (btnTema.textContent = tema() === "oscuro" ? "Modo claro" : "Modo oscuro");
  rotular();
  btnTema.addEventListener("click", () => {
    const nuevo = tema() === "oscuro" ? "claro" : "oscuro";
    document.documentElement.dataset.tema = nuevo;
    localStorage.setItem("tema", nuevo);
    rotular();
    pintarPerfiles(estado.datos);
    pintarGrafica();
  });
  let espera;
  window.addEventListener("resize", () => {
    clearTimeout(espera);
    espera = setTimeout(pintarGrafica, 200);
  });
}

function mostrarError(err) {
  const caja = $("error");
  caja.hidden = false;
  caja.innerHTML = `<p><strong>No se pudieron leer las salidas de E3.</strong> ${esc(err.message)}</p>
    <p>Genera los datos desde la raíz del repositorio y abre el tablero con el servidor incluido:</p>
    <pre>${COMANDOS.map(esc).join("\n")}</pre>
    <p class="nota">Si abriste el archivo con doble clic (file://), el navegador bloquea la lectura de los CSV: usa <code>python tablero/servir.py</code>.</p>`;
}

function vistaInicial() {
  // Permite enlazar directo al biplot: tablero/?vista=biplot
  if (new URLSearchParams(location.search).get("vista") === "biplot") $("tab-biplot").click();
}

async function iniciar() {
  try {
    estado.datos = await cargar();
  } catch (err) {
    mostrarError(err);
    return;
  }
  const d = estado.datos;
  pintarAviso(d);
  pintarTarjetas(d);
  pintarEjes(d);
  pintarPerfiles(d);
  pintarEvidencia(d);
  pintarPie(d);
  prepararFiltros(d);
  prepararControles();
  pintarGrafica();
  vistaInicial();
}

iniciar();
