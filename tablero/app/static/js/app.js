// Tablero analítico Olist — lógica de presentación.
// Responsabilidad: llamadas fetch a GET /api/filtros y GET /api/datos,
// renderizado de los 7 gráficos y aplicación de filtros. No contiene logica
// de negocio ni SQL.

const NAVY = "#22304C";
const NAVY_SUAVE = "#33445F";
const TERRACOTA = "#B4552F";
const VERDE = "#2E7D5B";
const GRIS = "#5C6B85";
const GRIS_TEXTO = "#485873";
const FUENTE_GRAFICOS = '"Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, Arial, sans-serif';

// Parte nombres largos en varias líneas para que se lean completos en el eje.
function partirTexto(texto, maximo = 22) {
  if (texto == null) {
    return "";
  }
  const palabras = String(texto).replace(/_/g, " ").split(/\s+/).filter(Boolean);
  const lineas = [];
  let actual = "";
  palabras.forEach((palabra) => {
    const candidata = actual ? actual + " " + palabra : palabra;
    if (candidata.length <= maximo) {
      actual = candidata;
    } else {
      if (actual) {
        lineas.push(actual);
      }
      actual = palabra;
    }
  });
  if (actual) {
    lineas.push(actual);
  }
  return lineas;
}

function nombreCategoria(texto) {
  if (texto == null) {
    return "";
  }
  return String(texto).replace(/_/g, " ");
}

const MESES_CORTOS = [
  "ene", "feb", "mar", "abr", "may", "jun",
  "jul", "ago", "sep", "oct", "nov", "dic"
];

function nombreMes(mes) {
  if (!mes) {
    return "";
  }
  const partes = String(mes).split("-");
  const indice = parseInt(partes[1], 10) - 1;
  if (partes.length < 2 || !MESES_CORTOS[indice]) {
    return String(mes);
  }
  return MESES_CORTOS[indice] + " " + partes[0];
}

function porcentajeSobreTotal(valor, total) {
  if (!total) {
    return 0;
  }
  return (Number(valor) / Number(total)) * 100;
}

// Plugin propio: escribe el porcentaje encima (o dentro) de cada barra.
const pluginPorcentajeBarras = {
  id: "porcentajeBarras",
  afterDatasetsDraw(chart, args, opciones) {
    if (!opciones || !Array.isArray(opciones.valores)) {
      return;
    }
    const meta = chart.getDatasetMeta(0);
    if (!meta || !meta.data || !meta.data.length) {
      return;
    }
    const { ctx, chartArea } = chart;
    const horizontal = chart.options.indexAxis === "y";
    ctx.save();
    ctx.font = "700 12px " + FUENTE_GRAFICOS;
    meta.data.forEach((barra, i) => {
      const valor = opciones.valores[i];
      if (valor == null || Number.isNaN(valor)) {
        return;
      }
      const texto = fmtPorcentaje(valor, 1);
      const ancho = ctx.measureText(texto).width;
      if (horizontal) {
        const inicio = Math.min(barra.base, barra.x);
        const fin = Math.max(barra.base, barra.x);
        ctx.textBaseline = "middle";
        if (fin - inicio >= ancho + 14) {
          ctx.textAlign = "right";
          ctx.fillStyle = "#FFFFFF";
          ctx.fillText(texto, fin - 6, barra.y);
        } else {
          ctx.textAlign = "left";
          ctx.fillStyle = NAVY;
          const x = Math.min(fin + 6, chartArea.right - ancho - 2);
          ctx.fillText(texto, Math.max(x, inicio + 2), barra.y);
        }
      } else {
        const espacioPorBarra = chartArea.width / meta.data.length;
        const rotar = espacioPorBarra < ancho + 8;
        if (rotar) {
          ctx.save();
          ctx.translate(barra.x, barra.y - 6);
          ctx.rotate(-Math.PI / 2);
          ctx.textAlign = "left";
          ctx.textBaseline = "middle";
          ctx.fillStyle = NAVY;
          ctx.fillText(texto, 0, 0);
          ctx.restore();
          return;
        }
        const x = Math.min(
          Math.max(barra.x, chartArea.left + ancho / 2),
          chartArea.right - ancho / 2
        );
        ctx.textAlign = "center";
        if (barra.y - 6 - 12 >= chartArea.top) {
          ctx.textBaseline = "bottom";
          ctx.fillStyle = NAVY;
          ctx.fillText(texto, x, barra.y - 6);
        } else {
          ctx.textBaseline = "top";
          ctx.fillStyle = "#FFFFFF";
          ctx.fillText(texto, x, barra.y + 6);
        }
      }
    });
    ctx.restore();
  }
};
Chart.register(pluginPorcentajeBarras);

const PAGO_ESPANOL = {
  credit_card: "Tarjeta de cr\u00e9dito",
  boleto: "Boleto bancario",
  voucher: "Bono",
  debit_card: "Tarjeta d\u00e9bito"
};

let instancias = {};

const $ = (id) => document.getElementById(id);

// ---------- Formateo es-CO ----------
function fmtNumero(n, decimales = 2) {
  if (n == null) {
    return "-";
  }
  const negativo = n < 0;
  const partes = Math.abs(Number(n)).toFixed(decimales).split(".");
  const entera = partes[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const signo = negativo ? "-" : "";
  if (decimales === 0 || partes.length < 2) {
    return signo + entera;
  }
  return signo + entera + "," + partes[1];
}

function fmtMoneda(n) {
  if (n == null) {
    return "-";
  }
  return "R$ " + fmtNumero(n, 2);
}

function fmtPorcentaje(n, decimales = 1) {
  if (n == null) {
    return "- %";
  }
  return fmtNumero(n, decimales) + " %";
}

function nombrePago(tipo) {
  return PAGO_ESPANOL[tipo] || tipo;
}

function codigoCorto(id) {
  if (!id) {
    return "-";
  }
  return String(id).slice(0, 8);
}

function fechaConsulta() {
  const hoy = new Date();
  return hoy.toLocaleDateString("es-CO", {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric"
  });
}

// ---------- Carga inicial ----------
async function init() {
  mostrarCarga(true);
  try {
    const respFiltros = await fetch("/api/filtros");
    if (!respFiltros.ok) {
      throw new Error("No se pudieron obtener los filtros.");
    }
    const filtros = await respFiltros.json();
    poblarFiltros(filtros);

    const anioSel = $("filtro-anio");
    const estadoSel = $("filtro-estado");
    anioSel.value = "Todos";
    estadoSel.value = "Todos";

    await cargarDatos("Todos", "Todos");
  } catch (e) {
    mostrarError("No se pudieron cargar los datos. Intente de nuevo m\u00e1s tarde.");
  } finally {
    mostrarCarga(false);
  }
}

function poblarFiltros(filtros) {
  const anioSel = $("filtro-anio");
  const estadoSel = $("filtro-estado");
  anioSel.innerHTML = "";
  estadoSel.innerHTML = "";

  (filtros.anios || []).forEach((a) => {
    const o = document.createElement("option");
    o.value = a;
    o.textContent = a === "Todos" ? "Todos" : String(a);
    anioSel.appendChild(o);
  });

  (filtros.estados || []).forEach((e) => {
    const o = document.createElement("option");
    o.value = e;
    o.textContent = e === "Todos" ? "Todos" : e;
    estadoSel.appendChild(o);
  });
}

// ---------- Eventos ----------
document.addEventListener("DOMContentLoaded", () => {
  $("filtro-anio").addEventListener("change", (e) =>
    cargarDatos(e.target.value, $("filtro-estado").value)
  );
  $("filtro-estado").addEventListener("change", (e) =>
    cargarDatos($("filtro-anio").value, e.target.value)
  );
  $("btn-limpiar").addEventListener("click", () => {
    $("filtro-anio").value = "Todos";
    $("filtro-estado").value = "Todos";
    cargarDatos("Todos", "Todos");
  });
  init();
});

// ---------- Carga de datos ----------
async function cargarDatos(anio, estado) {
  mostrarCarga(true);
  $("banner-error").style.display = "none";

  const params = new URLSearchParams();
  if (anio !== "Todos") {
    params.set("anio", anio);
  }
  if (estado !== "Todos") {
    params.set("estado", estado);
  }

  try {
    const resp = await fetch("/api/datos?" + params.toString());
    if (!resp.ok) {
      throw new Error("Error del servidor (" + resp.status + ").");
    }
    const datos = await resp.json();
    if (datos.error) {
      throw new Error(datos.error);
    }
    renderizar(datos);
  } catch (e) {
    mostrarError("No se pudieron cargar los datos de Supabase. Intente de nuevo m\u00e1s tarde.");
  } finally {
    mostrarCarga(false);
  }
}

function mostrarCarga(mostrar) {
  $("estado-carga").style.display = mostrar ? "block" : "none";
}

function mostrarError(mensaje) {
  const b = $("banner-error");
  b.textContent = mensaje;
  b.style.display = "block";
}

// ---------- Renderizado ----------
function renderizar(d) {
  const ind = d.indicadores || {};

  $("ind-ventas").textContent = fmtMoneda(ind.ventas);
  $("ind-pedidos").textContent = fmtNumero(ind.pedidos, 0);
  $("ind-ticket").textContent = fmtMoneda(ind.ticket_promedio);
  $("ind-clientes").textContent = fmtNumero(ind.clientes, 0);
  $("ind-calificacion").textContent = fmtNumero(ind.calificacion_promedio, 2);
  $("ind-tardia").textContent = fmtPorcentaje(ind.porcentaje_entrega_tardia, 2);

  destruirGraficos();

  graficoVentasMes(d.ventas_por_mes);
  graficoCategorias(d.categorias, ind.ventas);
  graficoEstados(d.estados, ind.ventas);
  graficoPagos(d.pagos);
  graficoEntrega(d.entrega_por_mes);
  graficoSatisfaccion(d.satisfaccion);
  tablaVendedores(d.vendedores);

  lecturas(d);
  $("fecha-consulta").textContent = fechaConsulta();
}

function destruirGraficos() {
  Object.values(instancias).forEach((g) => {
    try {
      g.destroy();
    } catch (e) {
      // ignora
    }
  });
  instancias = {};
}

// ---------- Pregunta 1: ventas mes a mes (línea) ----------
function graficoVentasMes(datos) {
  const ctx = $("grafico-ventas-mes").getContext("2d");
  const lista = datos || [];
  instancias.ventasMes = new Chart(ctx, {
    type: "line",
    data: {
      labels: lista.map((x) => nombreMes(x.mes)),
      datasets: [
        {
          label: "Ventas",
          data: lista.map((x) => x.ventas),
          borderColor: NAVY,
          backgroundColor: NAVY,
          fill: false,
          tension: 0.15,
          pointBackgroundColor: NAVY,
          pointBorderColor: "#FFFFFF",
          pointBorderWidth: 2,
          pointRadius: 3
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          mode: "index",
          intersect: false,
          callbacks: {
            label: (c) => "Ventas: " + fmtMoneda(c.parsed.y)
          }
        }
      },
      scales: {
        x: {
          title: { display: true, text: "Mes", color: GRIS_TEXTO },
          ticks: {
            color: NAVY_SUAVE,
            font: { size: 12, weight: 600 },
            autoSkip: true,
            maxRotation: 0
          }
        },
        y: {
          beginAtZero: true,
          title: { display: true, text: "Ventas", color: GRIS_TEXTO },
          ticks: {
            color: GRIS_TEXTO,
            font: { size: 12 },
            callback: (v) => "R$ " + fmtNumero(v, 0)
          }
        }
      }
    }
  });
}

// ---------- Pregunta 2: categorías (Pareto, barras horizontales + línea acumulada) ----------
function graficoCategorias(datos, totalVentas) {
  const ctx = $("grafico-categorias").getContext("2d");
  const lista = datos || [];
  const porcentajes = lista.map((x) => porcentajeSobreTotal(x.ventas, totalVentas));
  instancias.categorias = new Chart(ctx, {
    type: "bar",
    indexAxis: "y",
    data: {
      labels: lista.map((x) => x.categoria),
      datasets: [
        {
          label: "Ventas",
          data: lista.map((x) => x.ventas),
          xAxisID: "x",
          backgroundColor: NAVY,
          barPercentage: 0.8,
          categoryPercentage: 0.82
        },
        {
          label: "% acumulado",
          type: "line",
          data: lista.map((x) => x.porcentaje_acumulado),
          xAxisID: "x1",
          borderColor: TERRACOTA,
          backgroundColor: TERRACOTA,
          fill: false,
          tension: 0.1,
          pointBackgroundColor: TERRACOTA,
          pointBorderColor: "#FFFFFF",
          pointBorderWidth: 2,
          pointRadius: 4
        }
      ]
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      layout: { padding: { top: 4, right: 10 } },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: (items) =>
              items.length ? nombreCategoria(items[0].label) : "",
            label: (c) => {
              if (c.dataset.label === "Ventas") {
                return (
                  "Ventas: " +
                  fmtMoneda(c.parsed.x) +
                  " (" +
                  fmtPorcentaje(porcentajeSobreTotal(c.parsed.x, totalVentas), 1) +
                  ")"
                );
              }
              return "% acumulado: " + fmtPorcentaje(c.parsed.x, 1);
            }
          }
        },
        porcentajeBarras: { valores: porcentajes }
      },
      scales: {
        x: {
          type: "linear",
          position: "bottom",
          beginAtZero: true,
          grace: "12%",
          title: { display: true, text: "Ventas", color: GRIS_TEXTO },
          ticks: {
            color: GRIS_TEXTO,
            font: { size: 11 },
            callback: (v) => "R$ " + fmtNumero(v, 0)
          }
        },
        x1: {
          type: "linear",
          position: "top",
          min: 0,
          max: 100,
          title: { display: true, text: "% acumulado", color: GRIS_TEXTO },
          ticks: {
            color: GRIS_TEXTO,
            font: { size: 11 },
            callback: (v) => v + " %"
          }
        },
        y: {
          ticks: {
            color: NAVY_SUAVE,
            font: { size: 12, weight: 600 },
            autoSkip: false,
            padding: 6,
            callback: (valor, indice) =>
              partirTexto(lista[indice] ? lista[indice].categoria : valor, 22)
          }
        }
      }
    }
  });
}

// ---------- Pregunta 3: estados (barras verticales) ----------
function graficoEstados(datos, totalVentas) {
  const ctx = $("grafico-estados").getContext("2d");
  const lista = datos || [];
  const porcentajes = lista.map((x) => porcentajeSobreTotal(x.ventas, totalVentas));
  instancias.estados = new Chart(ctx, {
    type: "bar",
    data: {
      labels: lista.map((x) => x.estado),
      datasets: [
        {
          label: "Ventas",
          data: lista.map((x) => x.ventas),
          backgroundColor: NAVY,
          borderRadius: 4
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      layout: { padding: { top: 48 } },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (c) =>
              "Ventas: " +
              fmtMoneda(c.parsed.y) +
              " (" +
              fmtPorcentaje(porcentajeSobreTotal(c.parsed.y, totalVentas), 1) +
              ")"
          }
        },
        porcentajeBarras: { valores: porcentajes }
      },
      scales: {
        x: {
          ticks: {
            color: NAVY_SUAVE,
            font: { size: 12, weight: 700 },
            autoSkip: false
          }
        },
        y: {
          beginAtZero: true,
          title: { display: true, text: "Ventas", color: GRIS_TEXTO },
          ticks: {
            color: GRIS_TEXTO,
            font: { size: 11 },
            callback: (v) => "R$ " + fmtNumero(v, 0)
          }
        }
      }
    }
  });
}

// ---------- Pregunta 4: pagos (anillo) ----------
function graficoPagos(datos) {
  const ctx = $("grafico-pagos").getContext("2d");
  const lista = datos || [];
  const colores = [NAVY, TERRACOTA, VERDE, GRIS, "#8A97A8"];
  instancias.pagos = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: lista.map((x) => nombrePago(x.tipo)),
      datasets: [
        {
          data: lista.map((x) => x.porcentaje_pedidos),
          backgroundColor: colores.slice(0, lista.length),
          borderColor: "#FFFFFF",
          borderWidth: 2
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "72%",
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            color: NAVY_SUAVE,
            font: { size: 12, weight: 600 },
            boxWidth: 12,
            padding: 16
          }
        },
        tooltip: {
          callbacks: {
            label: (ctx) => ctx.label + ": " + fmtNumero(ctx.parsed, 1) + " %"
          }
        }
      }
    }
  });
}

// ---------- Pregunta 5: entregas (barras días promedio + línea % tardío) ----------
function graficoEntrega(datos) {
  const ctx = $("grafico-entrega").getContext("2d");
  const lista = datos || [];
  instancias.entrega = new Chart(ctx, {
    type: "bar",
    data: {
      labels: lista.map((x) => nombreMes(x.mes)),
      datasets: [
        {
          label: "Días promedio de entrega",
          data: lista.map((x) => x.dias_promedio),
          yAxisID: "y",
          backgroundColor: NAVY,
          borderRadius: 4
        },
        {
          label: "% entregas tardías",
          type: "line",
          data: lista.map((x) => x.porcentaje_tardio),
          yAxisID: "y1",
          borderColor: TERRACOTA,
          backgroundColor: TERRACOTA,
          fill: false,
          tension: 0.1,
          pointBackgroundColor: TERRACOTA,
          pointBorderColor: "#FFFFFF",
          pointBorderWidth: 2,
          pointRadius: 4
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false }
      },
      scales: {
        x: {
          ticks: {
            color: NAVY_SUAVE,
            font: { size: 11, weight: 600 },
            autoSkip: true,
            maxRotation: 0
          }
        },
        y: {
          type: "linear",
          position: "left",
          beginAtZero: true,
          title: { display: true, text: "Días promedio", color: GRIS_TEXTO },
          ticks: { color: GRIS_TEXTO, font: { size: 11 } }
        },
        y1: {
          type: "linear",
          position: "right",
          min: 0,
          max: 100,
          title: { display: true, text: "% tardías", color: GRIS_TEXTO },
          ticks: {
            color: GRIS_TEXTO,
            font: { size: 11 },
            callback: (v) => v + " %"
          }
        }
      }
    }
  });
}

// ---------- Pregunta 6: satisfacción (barras distribución 1-5) ----------
function graficoSatisfaccion(datos) {
  const ctx = $("grafico-satisfaccion").getContext("2d");
  const dist = (datos && datos.distribucion) || {};
  const labels = ["1", "2", "3", "4", "5"];
  const valores = labels.map((l) => dist[l] || 0);
  const total = valores.reduce((a, b) => a + b, 0);
  const porcentajes = valores.map((v) => porcentajeSobreTotal(v, total));

  instancias.satisfaccion = new Chart(ctx, {
    type: "bar",
    data: {
      labels: labels,
      datasets: [
        {
          label: "Pedidos",
          data: valores,
          backgroundColor: NAVY,
          borderRadius: 4
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      layout: { padding: { top: 48 } },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (c) =>
              "Pedidos: " +
              fmtNumero(c.parsed.y, 0) +
              " (" +
              fmtPorcentaje(porcentajeSobreTotal(c.parsed.y, total), 1) +
              ")"
          }
        },
        porcentajeBarras: { valores: porcentajes }
      },
      scales: {
        x: {
          title: { display: true, text: "Calificación", color: GRIS_TEXTO },
          ticks: {
            color: NAVY_SUAVE,
            font: { size: 12, weight: 700 }
          }
        },
        y: {
          beginAtZero: true,
          title: { display: true, text: "Pedidos", color: GRIS_TEXTO },
          ticks: { color: GRIS_TEXTO, font: { size: 11 } }
        }
      }
    }
  });

  if (datos) {
    $("sat-prom-atiempo").textContent = fmtNumero(datos.promedio_a_tiempo, 2);
    $("sat-prom-tardia").textContent = fmtNumero(datos.promedio_tardia, 2);
  }
}

// ---------- Pregunta 7: vendedores (tabla) ----------
function tablaVendedores(datos) {
  const tbody = $("tbody-vendedores");
  tbody.innerHTML = "";
  const lista = datos || [];
  lista.forEach((v, i) => {
    const tr = document.createElement("tr");
    tr.innerHTML =
      '<td class="posicion" data-label="Posición">' + (i + 1) + "</td>" +
      '<td data-label="Vendedor" title="' + (v.id_vendedor || "") + '">' +
      codigoCorto(v.id_vendedor) + "</td>" +
      '<td data-label="Ciudad">' + (v.ciudad || "-") + "</td>" +
      '<td data-label="Estado">' + (v.estado || "-") + "</td>" +
      '<td data-label="Ventas">' + fmtMoneda(v.ventas) + "</td>" +
      '<td data-label="Pedidos">' + fmtNumero(v.pedidos, 0) + "</td>";
    tbody.appendChild(tr);
  });
}

// ---------- Frases de lectura ----------
function lecturas(d) {
  const ind = d.indicadores || {};
  const totalVentas = ind.ventas || 0;

  // P1
  const vp = d.ventas_por_mes || [];
  if (vp.length) {
    const mejor = vp.reduce((a, b) => (a.ventas >= b.ventas ? a : b), vp[0]);
    $("lectura-p1").textContent =
      "El mes de mayor venta fue " +
      nombreMes(mejor.mes) +
      ", con " +
      fmtMoneda(mejor.ventas) +
      ".";
  } else {
    $("lectura-p1").textContent = "Sin datos de ventas por mes.";
  }

  // P2
  const cat = d.categorias || [];
  if (cat.length && totalVentas) {
    const share = (cat[0].ventas / totalVentas) * 100;
    $("lectura-p2").textContent =
      nombreCategoria(cat[0].categoria) +
      " concentra el " +
      fmtPorcentaje(share, 1) +
      " de las ventas.";
  } else {
    $("lectura-p2").textContent = "Sin datos de categorías.";
  }

  // P3
  const es = d.estados || [];
  if (es.length && totalVentas) {
    const share = (es[0].ventas / totalVentas) * 100;
    $("lectura-p3").textContent =
      es[0].estado +
      " concentra el " +
      fmtPorcentaje(share, 1) +
      " de las ventas.";
  } else {
    $("lectura-p3").textContent = "Sin datos de estados.";
  }

  // P4
  const pg = d.pagos || [];
  if (pg.length) {
    const top = pg.reduce(
      (a, b) => (a.porcentaje_pedidos >= b.porcentaje_pedidos ? a : b),
      pg[0]
    );
    $("lectura-p4").textContent =
      "El " +
      fmtPorcentaje(top.porcentaje_pedidos, 1) +
      " de los pedidos se pagan con " +
      nombrePago(top.tipo) +
      ".";
  } else {
    $("lectura-p4").textContent = "Sin datos de pagos.";
  }

  // P5
  const ent = d.entrega_por_mes || [];
  if (ent.length) {
    const peor = ent.reduce(
      (a, b) => (a.porcentaje_tardio >= b.porcentaje_tardio ? a : b),
      ent[0]
    );
    $("lectura-p5").textContent =
      "En " +
      nombreMes(peor.mes) +
      " el " +
      fmtPorcentaje(peor.porcentaje_tardio, 1) +
      " de las entregas llegaron tarde.";
  } else {
    $("lectura-p5").textContent = "Sin datos de entrega.";
  }

  // P6
  const sat = d.satisfaccion || {};
  $("lectura-p6").textContent =
    "Los pedidos con entrega a tiempo se califican con " +
    fmtNumero(sat.promedio_a_tiempo, 2) +
    " en promedio frente a " +
    fmtNumero(sat.promedio_tardia, 2) +
    " en las entregas tardías.";

  // P7
  const vv = d.vendedores || [];
  if (vv.length) {
    const top = vv[0];
    $("lectura-p7").textContent =
      "El vendedor " +
      codigoCorto(top.id_vendedor) +
      " (" +
      top.ciudad +
      " - " +
      top.estado +
      ") es el que más vende, con " +
      fmtMoneda(top.ventas) +
      " y " +
      fmtNumero(top.pedidos, 0) +
      " pedidos.";
  } else {
    $("lectura-p7").textContent = "Sin datos de vendedores.";
  }
}
