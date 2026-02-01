from flask import Flask, render_template, request, jsonify
import io
import base64

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")  
import matplotlib.pyplot as plt


app = Flask(__name__)


app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


def fig_to_data_uri(fig) -> str:
    """Convierte una figura matplotlib a Data URI base64 para mostrar en <img>."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode("utf-8")
    return f"data:image/png;base64,{b64}"


def safe_read_csv(file_storage) -> pd.DataFrame:
    """Lee CSV con ciertas tolerancias y validaciones básicas."""
   
    raw = file_storage.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")

   
    data = io.StringIO(text)

    
    df = pd.read_csv(data)

    if df.empty:
        raise ValueError("El CSV está vacío o no se pudo interpretar correctamente.")

    return df


def compute_basic_stats(df: pd.DataFrame) -> dict:
    """Estadísticos básicos para columnas numéricas."""
    num_df = df.select_dtypes(include=[np.number])
    if num_df.shape[1] == 0:
        return {"note": "No hay columnas numéricas para calcular estadísticos."}

    stats = {}
    for col in num_df.columns:
        series = num_df[col].dropna()
        if series.empty:
            stats[col] = {"mean": None, "median": None, "min": None, "max": None, "std": None}
        else:
            stats[col] = {
                "mean": float(series.mean()),
                "median": float(series.median()),
                "min": float(series.min()),
                "max": float(series.max()),
                "std": float(series.std(ddof=1)) if len(series) > 1 else 0.0
            }
    return stats


def make_corr_heatmap(df: pd.DataFrame):
    """Heatmap de correlación con matplotlib puro."""
    num_df = df.select_dtypes(include=[np.number]).dropna(axis=1, how="all")
    if num_df.shape[1] < 2:
        return None, "No hay suficientes columnas numéricas (se requieren al menos 2) para correlación."

    corr = num_df.corr(numeric_only=True)

    fig, ax = plt.subplots(figsize=(7, 5))
    im = ax.imshow(corr.values, aspect="auto")
    ax.set_title("Matriz de correlación (Pearson)")
    ax.set_xticks(range(len(corr.columns)))
    ax.set_yticks(range(len(corr.columns)))
    ax.set_xticklabels(corr.columns, rotation=45, ha="right")
    ax.set_yticklabels(corr.columns)

    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label("Correlación")

    
    for i in range(corr.shape[0]):
        for j in range(corr.shape[1]):
            ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center", fontsize=8)

    fig.tight_layout()
    return fig, None


def make_histograms(df: pd.DataFrame):
    """Genera un histograma por variable numérica."""
    num_df = df.select_dtypes(include=[np.number])
    images = []

    if num_df.shape[1] == 0:
        return images, "No hay columnas numéricas para histogramas."

    for col in num_df.columns:
        series = num_df[col].dropna()
        if series.empty:
            continue

        fig, ax = plt.subplots(figsize=(6.5, 4))
        ax.hist(series, bins=20)
        ax.set_title(f"Histograma: {col}")
        ax.set_xlabel(col)
        ax.set_ylabel("Frecuencia")
        fig.tight_layout()

        images.append({
            "title": f"Histograma: {col}",
            "data_uri": fig_to_data_uri(fig)
        })

    if not images:
        return images, "No se pudieron generar histogramas (datos vacíos o solo NaN)."
    return images, None


def make_boxplot_by_category(df: pd.DataFrame):
    """
    Boxplot por una variable categórica vs una numérica.
    - Toma la primera categórica y la primera numérica.
    """
    cat_cols = df.select_dtypes(include=["object", "category", "bool"]).columns.tolist()
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()

    if not cat_cols or not num_cols:
        return None, "No hay combinación suficiente (categórica + numérica) para boxplot."

    cat_col = cat_cols[0]
    num_col = num_cols[0]

    
    top_cats = df[cat_col].astype(str).value_counts().head(8).index.tolist()
    filtered = df[df[cat_col].astype(str).isin(top_cats)][[cat_col, num_col]].dropna()

    if filtered.empty:
        return None, "No hay datos válidos para el boxplot tras filtrar."

    groups = []
    labels = []
    for cat in top_cats:
        vals = filtered.loc[filtered[cat_col].astype(str) == cat, num_col].dropna().values
        if len(vals) > 0:
            groups.append(vals)
            labels.append(cat)

    if len(groups) < 2:
        return None, "No hay suficientes categorías con datos para boxplot."

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.boxplot(groups, labels=labels, showfliers=True)
    ax.set_title(f"Boxplot de {num_col} por {cat_col} (top categorías)")
    ax.set_xlabel(cat_col)
    ax.set_ylabel(num_col)
    plt.xticks(rotation=25, ha="right")
    fig.tight_layout()

    return fig, None


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    if "csv" not in request.files:
        return jsonify({"ok": False, "error": "No se encontró el archivo (campo 'csv')."}), 400

    f = request.files["csv"]
    if f.filename.strip() == "":
        return jsonify({"ok": False, "error": "Nombre de archivo vacío."}), 400

    if not f.filename.lower().endswith(".csv"):
        return jsonify({"ok": False, "error": "El archivo debe ser .csv"}), 400

    try:
        df = safe_read_csv(f)
    except Exception as e:
        return jsonify({"ok": False, "error": f"No se pudo leer el CSV: {str(e)}"}), 400

    
    rows, cols = df.shape
    dtypes = {c: str(df[c].dtype) for c in df.columns}

   
    nulls = df.isna().sum().to_dict()

    
    stats = compute_basic_stats(df)

    
    heatmap_fig, heatmap_note = make_corr_heatmap(df)
    heatmap_img = fig_to_data_uri(heatmap_fig) if heatmap_fig else None

   
    hist_imgs, hist_note = make_histograms(df)

   
    box_fig, box_note = make_boxplot_by_category(df)
    box_img = fig_to_data_uri(box_fig) if box_fig else None

    
    summary_lines = []
    summary_lines.append(f"Dimensiones: {rows} filas x {cols} columnas")
    summary_lines.append("")
    summary_lines.append("Tipos de datos (primeras columnas):")
    for i, (k, v) in enumerate(dtypes.items()):
        if i >= 12:
            summary_lines.append("... (se omiten más columnas)")
            break
        summary_lines.append(f"- {k}: {v}")

    summary_lines.append("")
    summary_lines.append("Valores nulos por columna (primeras columnas):")
    for i, (k, v) in enumerate(nulls.items()):
        if i >= 12:
            summary_lines.append("... (se omiten más columnas)")
            break
        summary_lines.append(f"- {k}: {v}")

    if isinstance(stats, dict) and "note" in stats:
        summary_lines.append("")
        summary_lines.append(f"Estadísticos: {stats['note']}")
    else:
        summary_lines.append("")
        summary_lines.append("Estadísticos básicos (mean, median, min, max, std) - primeras numéricas:")
        shown = 0
        for col, st in stats.items():
            summary_lines.append(
                f"- {col}: mean={st['mean']:.4f} | median={st['median']:.4f} | min={st['min']:.4f} | max={st['max']:.4f} | std={st['std']:.4f}"
            )
            shown += 1
            if shown >= 8:
                summary_lines.append("... (se omiten más columnas)")
                break

    return jsonify({
        "ok": True,
        "kpis": {
            "rows": rows,
            "cols": cols,
            "nulls_total": int(df.isna().sum().sum()),
            "numeric_cols": int(df.select_dtypes(include=[np.number]).shape[1]),
        },
        "summary_text": "\n".join(summary_lines),
        "tables": {
            "dtypes": dtypes,
            "nulls": nulls,
            "stats": stats
        },
        "images": {
            "heatmap": {
                "title": "Matriz de correlación (heatmap)",
                "data_uri": heatmap_img,
                "note": heatmap_note
            },
            "histograms": {
                "note": hist_note,
                "items": hist_imgs
            },
            "boxplot": {
                "title": "Boxplot por variable categórica",
                "data_uri": box_img,
                "note": box_note
            }
        }
    })


if __name__ == "__main__":
   
    app.run(debug=True)
