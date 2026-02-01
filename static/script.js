const csvFile = document.getElementById("csvFile");
const btnAnalyze = document.getElementById("btnAnalyze");
const btnClear = document.getElementById("btnClear");

const statusText = document.getElementById("statusText");
const fileText = document.getElementById("fileText");
const statusBadge = document.getElementById("statusBadge");

const kpiRows = document.getElementById("kpiRows");
const kpiCols = document.getElementById("kpiCols");
const kpiNulls = document.getElementById("kpiNulls");
const kpiNum = document.getElementById("kpiNum");

const summaryBox = document.getElementById("summaryBox");

const imgHeatmap = document.getElementById("imgHeatmap");
const heatmapPlaceholder = document.getElementById("heatmapPlaceholder");
const heatmapNote = document.getElementById("heatmapNote");

const imgBox = document.getElementById("imgBox");
const boxPlaceholder = document.getElementById("boxPlaceholder");
const boxNote = document.getElementById("boxNote");

const histContainer = document.getElementById("histContainer");
const histNote = document.getElementById("histNote");

csvFile.addEventListener("change", () => {
  if (csvFile.files && csvFile.files[0]) {
    fileText.textContent = csvFile.files[0].name;
  } else {
    fileText.textContent = "No cargado";
  }
});

btnClear.addEventListener("click", () => {
  csvFile.value = "";
  fileText.textContent = "No cargado";
  statusText.textContent = "Listo";
  statusBadge.textContent = "Sin ejecutar";

  kpiRows.textContent = "—";
  kpiCols.textContent = "—";
  kpiNulls.textContent = "—";
  kpiNum.textContent = "—";

  summaryBox.textContent = "📌 Aquí aparecerá el resumen del EDA...";

  // limpiar imágenes
  imgHeatmap.style.display = "none";
  imgHeatmap.src = "";
  heatmapPlaceholder.style.display = "flex";
  heatmapNote.textContent = "—";

  imgBox.style.display = "none";
  imgBox.src = "";
  boxPlaceholder.style.display = "flex";
  boxNote.textContent = "—";

  histContainer.innerHTML = "";
  histNote.textContent = "—";
});

btnAnalyze.addEventListener("click", async () => {
  if (!csvFile.files || !csvFile.files[0]) {
    alert("Primero selecciona un archivo CSV.");
    return;
  }

  statusText.textContent = "Analizando...";
  statusBadge.textContent = "Procesando...";

  const formData = new FormData();
  formData.append("csv", csvFile.files[0]);

  try {
    const res = await fetch("/analyze", {
      method: "POST",
      body: formData
    });

    const data = await res.json();

    if (!data.ok) {
      throw new Error(data.error || "Error desconocido");
    }

    // KPIs
    kpiRows.textContent = data.kpis.rows;
    kpiCols.textContent = data.kpis.cols;
    kpiNulls.textContent = data.kpis.nulls_total;
    kpiNum.textContent = data.kpis.numeric_cols;

    // Texto resumen
    summaryBox.textContent = data.summary_text;

    // Heatmap
    if (data.images.heatmap.data_uri) {
      imgHeatmap.src = data.images.heatmap.data_uri;
      imgHeatmap.style.display = "block";
      heatmapPlaceholder.style.display = "none";
      heatmapNote.textContent = "OK";
    } else {
      imgHeatmap.style.display = "none";
      heatmapPlaceholder.style.display = "flex";
      heatmapNote.textContent = data.images.heatmap.note || "No disponible";
    }

    // Boxplot
    if (data.images.boxplot.data_uri) {
      imgBox.src = data.images.boxplot.data_uri;
      imgBox.style.display = "block";
      boxPlaceholder.style.display = "none";
      boxNote.textContent = "OK";
    } else {
      imgBox.style.display = "none";
      boxPlaceholder.style.display = "flex";
      boxNote.textContent = data.images.boxplot.note || "No disponible";
    }

    // Histogramas
    histContainer.innerHTML = "";
    const histItems = data.images.histograms.items || [];
    if (histItems.length > 0) {
      histNote.textContent = `Generados: ${histItems.length}`;
      histItems.forEach(item => {
        const wrapper = document.createElement("div");
        wrapper.className = "hist-item";

        const head = document.createElement("header");
        const h4 = document.createElement("h4");
        h4.textContent = item.title;
        const small = document.createElement("small");
        small.textContent = "OK";
        head.appendChild(h4);
        head.appendChild(small);

        const imgWrap = document.createElement("div");
        imgWrap.className = "img-wrap";

        const img = document.createElement("img");
        img.className = "img";
        img.style.display = "block";
        img.src = item.data_uri;
        img.alt = item.title;

        imgWrap.appendChild(img);
        wrapper.appendChild(head);
        wrapper.appendChild(imgWrap);
        histContainer.appendChild(wrapper);
      });
    } else {
      histNote.textContent = data.images.histograms.note || "No disponible";
      const empty = document.createElement("div");
      empty.className = "placeholder";
      empty.textContent = "No hay histogramas para mostrar.";
      histContainer.appendChild(empty);
    }

    statusText.textContent = "Listo";
    statusBadge.textContent = "Completado ✅";

  } catch (err) {
    statusText.textContent = "Error";
    statusBadge.textContent = "Falló ❌";
    alert("Error: " + err.message);
  }
});
