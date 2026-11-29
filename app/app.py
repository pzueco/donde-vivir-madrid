import html
import math

import folium
import gradio as gr
import pandas as pd
import plotly.graph_objects as go

from recomendador import (
    ANO_BASE, ANO_ULTIMO, B, COL_SUBIDA, DIAS_LABORABLES, ETIQUETAS, EVOLUCION, FACTOR_RODEO,
    INDICES, LUGARES, MIN_VIVIENDAS, PERFILES, PUNTO_BARRIO, SERIE_MADRID, TIPOS_LUGAR,
    VELOCIDAD_A_PIE,
    asequibilidad, barrio_de, columna_precio, dentro_de_madrid, enlace_google_maps, enlace_ruta,
    geocodificar, idx_transporte_trabajo, lugares_cerca, minutos_hasta, nombre_visible,
    rango_precio, recomendar, trayecto, ANUNCIOS_VAC,
)

# En Hugging Face (ZeroGPU) hace falta al menos una función marcada con @spaces.GPU.
# No usa la GPU para nada; en local, sin la librería "spaces", se ignora.
try:
    import spaces

    @spaces.GPU(duration=1)
    def _activar_zerogpu():
        return None
except ImportError:
    pass

B_WGS84 = B.to_crs(4326)

# =====================================================================================
# CONFIGURACIÓN
# =====================================================================================
PARA_QUIEN = {
    "🙋  Para mí": "solo",
    "👨‍👩‍👧  Pareja o familia": "familia",
    "🎓  Compartir piso": "compartir",
}
CONFIG_PARA_QUIEN = {
    "solo": {
        "habitaciones": ["Estudio", "1"], "habitacion": "1", "perfil": "joven",
        "presupuesto": (300, 3000, 1000), "texto_presupuesto": "Presupuesto para el piso (€/mes)",
        "texto_habitaciones": "Habitaciones",
    },
    "familia": {
        "habitaciones": ["1", "2", "3", "4 o más"], "habitacion": "2", "perfil": "familia",
        "presupuesto": (500, 4000, 1400), "texto_presupuesto": "Presupuesto para el piso (€/mes)",
        "texto_habitaciones": "Habitaciones",
    },
    "compartir": {
        "habitaciones": ["2", "3", "4", "5"], "habitacion": "3", "perfil": "estudiante",
        "presupuesto": (150, 1200, 450), "texto_presupuesto": "Presupuesto para TU habitación (€/mes)",
        "texto_habitaciones": "Habitaciones del piso que compartes",
    },
}
M2_POR_HABITACIONES = {"Estudio": 35, "1": 50, "2": 70, "3": 90, "4": 110, "4 o más": 115, "5": 130}

ZONAS_TRABAJO = {
    "Teletrabajo / no lo sé": None,
    "Nuevos Ministerios / AZCA": (40.4466, -3.6920),
    "Plaza de Castilla / Cuatro Torres": (40.4770, -3.6880),
    "Sol / Centro": (40.4169, -3.7035),
    "Gran Vía / Callao": (40.4200, -3.7058),
    "Atocha": (40.4065, -3.6895),
    "Méndez Álvaro": (40.3955, -3.6780),
    "Moncloa": (40.4350, -3.7190),
    "Ciudad Universitaria": (40.4450, -3.7280),
    "Las Tablas": (40.5050, -3.6700),
    "IFEMA / Campo de las Naciones": (40.4630, -3.6160),
    "Julián Camarillo (San Blas)": (40.4400, -3.6250),
    "Aeropuerto T4": (40.4910, -3.5930),
    "Hospital La Paz": (40.4810, -3.6870),
    "Hospital 12 de Octubre": (40.3750, -3.6990),
}

MODOS = {
    "🚇 Transporte público": "transporte",
    "🚲 Bici": "bici",
    "🚗 Coche (sin tráfico)": "coche",
    "🚶 Andando": "andando",
}

VISTA_RECOMENDADOS = "⭐ Barrios recomendados para ti"
VISTA_TIEMPOS = "⏱️ Cuánto tardo desde cada barrio"

TIPOS_POR_DEFECTO = [
    "🍺 Bares y cafeterías", "🍽️ Restaurantes", "🌞 Terrazas", "🪩 Discotecas y bares de copas",
    "🗿 Monumentos y lugares de interés", "🏛️ Museos", "🌳 Parques", "⚽ Campos de fútbol",
    "💪 Gimnasios", "🛒 Supermercados y mercados", "🚇 Metro, Cercanías y Metro Ligero",
]
# Lo que se resume en la ficha de cada barrio
TIPOS_FICHA = [
    "🚇 Metro, Cercanías y Metro Ligero", "🛒 Supermercados y mercados", "🍺 Bares y cafeterías",
    "🍽️ Restaurantes", "🌞 Terrazas", "🌳 Parques", "💪 Gimnasios", "💊 Farmacias",
    "🏥 Centros de salud y hospitales", "🏫 Colegios y guarderías",
]
_PALETA = ["#f97316", "#db2777", "#7c3aed", "#2563eb", "#0891b2", "#16a34a", "#ca8a04", "#dc2626",
           "#9333ea", "#0d9488", "#ea580c", "#4f46e5", "#65a30d", "#be123c", "#0284c7", "#a16207",
           "#475569", "#c026d3", "#059669", "#b45309", "#1d4ed8", "#e11d48", "#15803d", "#7e22ce"]
COLOR_TIPO = {t: _PALETA[i % len(_PALETA)] for i, t in enumerate(TIPOS_LUGAR)}
MAX_EN_MAPA = 15     # lugares por tipo que se dibujan en el mapa
MAX_EN_TABLA = 5     # lugares por tipo que salen en la tabla
RADIO_FICHA = 800    # metros alrededor del centro del barrio

NOMBRE_A_BARRIO = {nombre_visible(b): b for b in sorted(B["barrio"])}
BARRIO_A_COD = dict(zip(B["barrio"], B["cod_barrio"]))
NINGUNO = "— Ninguno —"

FRANJAS = [
    (15, "Menos de 15 min", "#1a9850"),
    (30, "15–30 min", "#91cf60"),
    (45, "30–45 min", "#fee08b"),
    (60, "45–60 min", "#fc8d59"),
    (90, "60–90 min", "#d73027"),
]
FRANJAS_ESFUERZO = [
    (25, "Hasta 25 %", "#1a9850"),
    (30, "25–30 %", "#91cf60"),
    (35, "30–35 %", "#fee08b"),
    (40, "35–40 %", "#fc8d59"),
    (1000, "Más del 40 %", "#d73027"),
]
FRANJAS_MODELO = [   # diferencia entre el precio real y el que "debería" tener (%)
    (-10, "Más de un 10 % más barato", "#1a9850"),
    (-3, "Entre un 3 y un 10 % más barato", "#91cf60"),
    (3, "Lo esperado (±3 %)", "#ffffbf"),
    (10, "Entre un 3 y un 10 % más caro", "#fc8d59"),
    (1000, "Más de un 10 % más caro", "#d73027"),
]
COLOR_GRIS = "#bdbdbd"

TIPOS_BARRIO = {   # nombre → (color, descripción)
    "🎉 Centro con ambiente": ("#db2777", "Lo tiene todo cerca: ocio, cultura, salud y el mejor transporte. "
                              "A cambio, poca tranquilidad."),
    "🏙️ Barrio completo": ("#f97316", "Buenos servicios y transporte, y mucha vida de barrio: colegios, "
                          "deporte, comercio. El equilibrio."),
    "🏘️ Residencial de barrio": ("#7c3aed", "En la media en todo: barrios de toda la vida, sin grandes extremos."),
    "🌳 Periferia tranquila": ("#16a34a", "Mucha tranquilidad y espacio, pero menos servicios y peor transporte. "
                              "Mezcla zonas de chalets y barrios alejados del centro."),
}
COD_A_NOMBRE = {c: nombre_visible(b) for c, b in zip(B["cod_barrio"], B["barrio"])}
COD_A_PRECIO = dict(zip(B["cod_barrio"], B["eur_m2"]))

TEXTO_DIRECCION = "…o escribe la dirección exacta (opcional, solo Madrid capital)"
EJEMPLO_DIRECCION = "Ej.: Calle de Arturo Soria 320"
TEXTO_2026 = "Usar precios estimados de 2026 (según la tendencia de cada barrio)"

# =====================================================================================
# DISEÑO
# =====================================================================================
TEMA = gr.themes.Soft(
    primary_hue="orange",
    secondary_hue="violet",
    neutral_hue="slate",
    radius_size="lg",
    font=[gr.themes.GoogleFont("Poppins"), "ui-sans-serif", "sans-serif"],
)

# Foto: Gran Vía y Edificio Metrópolis desde el Círculo de Bellas Artes.
# Autor: Guzmán Lozano · Licencia CC BY 2.0 · Wikimedia Commons ("Vista de Madrid - Centro 14.jpg")
FOTO_PORTADA = "https://commons.wikimedia.org/wiki/Special:FilePath/Vista_de_Madrid_-_Centro_14.jpg?width=1920"

CSS = """
.gradio-container { max-width: 1400px !important; margin: auto !important; }

/* ---------- Portada con foto ---------- */
.hero {
    position: relative; overflow: hidden; border-radius: 28px;
    min-height: 430px; padding: 64px 52px 56px;
    display: flex; flex-direction: column; justify-content: flex-end;
    background:
        linear-gradient(100deg, rgba(15, 23, 42, 0.92) 0%, rgba(30, 27, 75, 0.78) 38%,
                        rgba(157, 23, 77, 0.35) 70%, rgba(234, 88, 12, 0.15) 100%),
        url('FOTO_PORTADA') center 35% / cover no-repeat,
        linear-gradient(135deg, #0f172a 0%, #312e81 45%, #9d174d 75%, #ea580c 100%);
    color: white; box-shadow: 0 24px 60px rgba(49, 46, 129, 0.35);
}
.hero .etiqueta {
    display: inline-block; width: fit-content; margin-bottom: 14px; padding: 6px 14px;
    border-radius: 999px; font-size: 0.85rem; font-weight: 700; letter-spacing: 0.08em;
    text-transform: uppercase; background: linear-gradient(90deg, #f97316, #db2777); color: white;
}
.hero h1 { font-size: 3.4rem; font-weight: 800; margin: 0 0 14px; color: white !important; line-height: 1.05; }
.hero .subtitulo { font-size: 1.2rem; max-width: 640px; opacity: 0.95; color: white !important; margin: 0; }
.hero .chips { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 26px; }
.hero .chip {
    background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.3);
    backdrop-filter: blur(8px); padding: 8px 16px; border-radius: 999px;
    font-weight: 600; font-size: 0.92rem; color: white;
}
.hero .credito {
    position: absolute; right: 18px; bottom: 12px; font-size: 0.72rem; opacity: 0.75; color: white;
}
.hero .credito a { color: white !important; }

/* ---------- Pasos ---------- */
.pasos { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 20px 0 4px; }
.paso {
    border-radius: 18px; padding: 16px 18px; border: 1px solid var(--border-color-primary);
    background: var(--background-fill-secondary);
}
.paso b { display: block; font-size: 1.05rem; margin-bottom: 4px; }
.paso span { font-size: 0.9rem; opacity: 0.8; }
@media (max-width: 900px) { .pasos { grid-template-columns: repeat(2, 1fr); } .hero h1 { font-size: 2.4rem; } }

/* ---------- ¿Para quién buscas? ---------- */
.titulo-seccion { font-size: 1.35rem; font-weight: 800; margin: 4px 0 8px; }
#para-quien .wrap { display: grid !important; grid-template-columns: repeat(3, 1fr); gap: 14px; }
#para-quien label {
    justify-content: center !important; padding: 20px 14px !important;
    border-radius: 18px !important; border: 2px solid var(--border-color-primary) !important;
    font-size: 1.12rem !important; font-weight: 700 !important;
    background: var(--background-fill-secondary) !important;
    transition: transform 0.2s, box-shadow 0.2s, border-color 0.2s;
}
#para-quien label:hover { transform: translateY(-3px); box-shadow: 0 10px 24px rgba(0, 0, 0, 0.12); }
#para-quien label.selected {
    border-color: #f97316 !important;
    background: linear-gradient(135deg, rgba(249, 115, 22, 0.18), rgba(124, 58, 237, 0.18)) !important;
    box-shadow: 0 10px 26px rgba(249, 115, 22, 0.3);
}
#para-quien input[type="radio"] { display: none !important; }
#que-buscas .wrap { display: grid !important; grid-template-columns: repeat(2, 1fr); gap: 14px; }
#que-buscas label {
    justify-content: center !important; padding: 22px 14px !important;
    border-radius: 20px !important; border: 2px solid var(--border-color-primary) !important;
    font-size: 1.2rem !important; font-weight: 800 !important;
    background: var(--background-fill-secondary) !important; transition: transform 0.2s, box-shadow 0.2s;
}
#que-buscas label:hover { transform: translateY(-3px); box-shadow: 0 10px 24px rgba(0, 0, 0, 0.12); }
#que-buscas label.selected {
    border-color: #7c3aed !important; color: white !important;
    background: linear-gradient(135deg, #7c3aed, #db2777) !important;
    box-shadow: 0 10px 26px rgba(124, 58, 237, 0.35);
}
#que-buscas input[type="radio"] { display: none !important; }

/* ---------- Paneles, pestañas y botones ---------- */
.tarjeta {
    border-radius: 22px !important; padding: 18px !important;
    background: var(--background-fill-primary);
    box-shadow: 0 10px 35px rgba(15, 23, 42, 0.08);
    border: 1px solid var(--border-color-primary);
}
#tus-datos { border-left: 6px solid #f97316 !important; }
#pestanas > div > button[role="tab"], #pestanas button[role="tab"] {
    font-size: 1.05rem !important; font-weight: 700 !important; padding: 12px 18px !important;
}
.boton-principal button, button.boton-principal {
    font-size: 1.08rem !important; font-weight: 700 !important; padding: 13px !important;
    border-radius: 14px !important; border: none !important; color: white !important;
    background: linear-gradient(90deg, #f97316, #db2777) !important;
    box-shadow: 0 8px 22px rgba(219, 39, 119, 0.3);
}
.intro { opacity: 0.85; margin-bottom: 6px; }
.resumen { font-size: 1.02rem; }
.pie { opacity: 0.7; font-size: 0.85rem; margin-top: 24px; text-align: center; }
""".replace("FOTO_PORTADA", FOTO_PORTADA)

PORTADA = """
<div class="hero">
  <span class="etiqueta">Datos abiertos · Machine learning</span>
  <h1>¿Dónde vivir<br>en Madrid?</h1>
  <p class="subtitulo">Encuentra tu barrio según tu presupuesto, dónde trabajas y lo que te importa.
  Con tiempos reales en transporte público, precios oficiales de alquiler y un modelo que te dice
  qué barrios están baratos para lo que ofrecen.</p>
  <div class="chips">
    <span class="chip">🏘️ 131 barrios</span>
    <span class="chip">🚇 842.456 trayectos calculados</span>
    <span class="chip">🍺 45.000 lugares</span>
    <span class="chip">🤖 Modelo LightGBM + SHAP</span>
    <span class="chip">🗺️ 100 % datos abiertos</span>
  </div>
  <div class="credito">Foto: Guzmán Lozano ·
    <a href="https://creativecommons.org/licenses/by/2.0/" target="_blank">CC BY 2.0</a> · Wikimedia Commons</div>
</div>
<div class="pasos">
  <div class="paso"><b>1 · 👤 Cuéntanos quién eres</b><span>Para quién buscas, presupuesto y dónde trabajas. Una sola vez.</span></div>
  <div class="paso"><b>2 · 🔍 Encuentra tu barrio</b><span>Los que mejor encajan contigo, en el mapa.</span></div>
  <div class="paso"><b>3 · 🏘️ Mira su ficha</b><span>Precio, tiempos, qué tiene cerca y si está caro.</span></div>
  <div class="paso"><b>4 · 🏡 Revisa un piso</b><span>¿Te cobran de más? ¿Qué hay alrededor?</span></div>
</div>
"""


# =====================================================================================
# UTILIDADES
# =====================================================================================
def resolver_trabajo(zona, direccion):
    """Devuelve (coordenadas, nombre para mostrar, aviso, ok).
    Si se ha escrito una dirección, tiene prioridad sobre la zona elegida."""
    if direccion and direccion.strip():
        r = geocodificar(direccion)
        if r is None:
            return None, None, (
                f"⚠️ No hemos encontrado «{direccion}». Prueba con calle, número y barrio, "
                "o elige una zona de la lista."
            ), False
        lat, lon, encontrada = r
        if not dentro_de_madrid(lat, lon):
            return None, None, (
                f"⚠️ «{encontrada}» está fuera del municipio de Madrid. "
                "Por ahora solo calculamos destinos dentro de Madrid capital."
            ), False
        return (lat, lon), "tu trabajo", f"📍 Tu trabajo: *{encontrada}*", True
    return ZONAS_TRABAJO[zona], zona, "", True


def es_compartido(para_quien):
    return PARA_QUIEN[para_quien] == "compartir"


def dividir_entre(para_quien, habitaciones):
    return int(habitaciones) if es_compartido(para_quien) else 1


def fila_barrio(nombre):
    return B[B["barrio"] == NOMBRE_A_BARRIO[nombre]].iloc[0]


def texto_minutos(mn):
    if mn is None or pd.isna(mn):
        return "más de 1 h 30"
    if mn >= 60:
        return f"{int(mn // 60)} h {int(mn % 60)} min"
    return f"{mn:.0f} min"


def euros(x):
    return f"{x:,.0f} €".replace(",", ".")


# ---------------------------------------------------------------- mapas
def mapa_base():
    return folium.Map(location=[40.42, -3.70], zoom_start=11, tiles="OpenStreetMap")


def marcar_trabajo(m, coords):
    if coords is not None:
        folium.Marker(
            coords, tooltip="Tu trabajo o centro de estudios",
            icon=folium.Icon(color="red", icon="briefcase", prefix="fa"),
        ).add_to(m)


def limites_de(gdf, margen=0.004):
    xmin, ymin, xmax, ymax = gdf.total_bounds
    return [[ymin - margen, xmin - margen], [ymax + margen, xmax + margen]]


def a_iframe(m, limites=None, alto=600):
    """Mapa → iframe. Por defecto encuadra todo Madrid; si no, los límites [[s, o], [n, e]]."""
    if limites is None:
        limites = limites_de(B_WGS84, 0)
    m.fit_bounds(limites)

    # Recalcular tamaño y encuadre cuando el mapa se hace visible o cambia de tamaño
    nombre = m.get_name()
    script = f"""
    <script>
    function reencuadrar() {{
        {nombre}.invalidateSize();
        {nombre}.fitBounds({limites});
    }}
    window.addEventListener('load', function() {{ setTimeout(reencuadrar, 300); }});
    window.addEventListener('resize', reencuadrar);
    </script>
    """
    m.get_root().html.add_child(folium.Element(script))

    pagina = m.get_root().render()
    return (
        f'<iframe srcdoc="{html.escape(pagina)}" '
        f'style="width:100%; height:{alto}px; border:none; border-radius:18px;"></iframe>'
    )


def leyenda(franjas, texto_gris):
    partes = [
        f'<span style="display:inline-block;width:14px;height:14px;background:{c};border-radius:4px;'
        f'margin:0 4px 0 12px;vertical-align:middle;"></span>{t}'
        for _, t, c in franjas
    ]
    partes.append(
        f'<span style="display:inline-block;width:14px;height:14px;background:{COLOR_GRIS};border-radius:4px;'
        f'margin:0 4px 0 12px;vertical-align:middle;"></span>{texto_gris}'
    )
    return f'<div style="margin-bottom:10px;">{"".join(partes)}</div>'


def color_por_franja(valor, franjas, tope):
    if pd.isna(valor) or valor > tope:
        return COLOR_GRIS
    for limite, _, color in franjas:
        if valor <= limite:
            return color
    return COLOR_GRIS


def mapa_coloreado(d, campos, alias, coords=None):
    """Mapa con cada barrio coloreado según su columna 'color'."""
    m = mapa_base()
    folium.GeoJson(
        d[campos + ["color", "geometry"]].to_json(),
        style_function=lambda f: {
            "fillColor": f["properties"]["color"], "color": "white",
            "weight": 0.6, "fillOpacity": 0.75,
        },
        tooltip=folium.GeoJsonTooltip(fields=campos, aliases=alias),
    ).add_to(m)
    marcar_trabajo(m, coords)
    return a_iframe(m)


# =====================================================================================
# 👤 TUS DATOS
# =====================================================================================
def cambiar_para_quien(opcion):
    """Adapta habitaciones, presupuesto, perfil y pesos a quién busca."""
    c = CONFIG_PARA_QUIEN[PARA_QUIEN[opcion]]
    minimo, maximo, valor = c["presupuesto"]
    pesos = [PERFILES[c["perfil"]].get(k, 0) for k in INDICES]
    return [
        gr.Radio(choices=c["habitaciones"], value=c["habitacion"], label=c["texto_habitaciones"]),
        gr.Slider(minimum=minimo, maximum=maximo, value=valor, label=c["texto_presupuesto"]),
        gr.Dropdown(value=c["perfil"]),
    ] + pesos


def m2_de_habitaciones(habitaciones):
    return M2_POR_HABITACIONES.get(habitaciones, 70)


def pesos_de_perfil(perfil):
    return [PERFILES[perfil].get(k, 0) for k in INDICES]


# =====================================================================================
# 🔍 ENCUENTRA TU BARRIO
# =====================================================================================
def mapa_recomendacion(res, coords):
    m = mapa_base()
    B_WGS84.explore(
        m=m, color="#888888", tooltip=["barrio", "distrito"],
        style_kwds={"fillOpacity": 0.05, "weight": 0.5},
    )
    if not res.empty:
        tooltip = ["nombre", "puntuacion", "alquiler_estimado"]
        if "minutos_trabajo" in res.columns:
            tooltip += ["minutos_trabajo", "coste_real"]
        tooltip.append("por_que")
        res.to_crs(4326).explore(
            m=m, column="puntuacion", cmap="YlOrRd", legend=True,
            legend_kwds={"caption": "Puntuación"},
            tooltip=tooltip,
            style_kwds={"color": "black", "weight": 1.2, "fillOpacity": 0.75},
        )
    marcar_trabajo(m, coords)
    return a_iframe(m)


def resumen_coste(res, valor_hora):
    """Frase comparando el barrio más barato con el más cercano al trabajo."""
    if "coste_real" not in res.columns or len(res) < 2:
        return ""
    barato = res.loc[res["alquiler_estimado"].idxmin()]
    cerca = res.loc[res["minutos_trabajo"].idxmin()]
    mejor = res.loc[res["coste_real"].idxmin()]
    texto = ""
    if barato["nombre"] != cerca["nombre"]:
        dif_euros = cerca["alquiler_estimado"] - barato["alquiler_estimado"]
        dif_horas = barato["horas_ano"] - cerca["horas_ano"]
        texto += (
            f"💡 **{barato['nombre']}** es el más barato de la lista ({barato['alquiler_estimado']:.0f} €/mes), "
            f"pero tardas {barato['minutos_trabajo']:.0f} min. "
            f"**{cerca['nombre']}** cuesta {dif_euros:.0f} € más al mes y te ahorra "
            f"**{dif_horas:.0f} horas al año** en transporte.\n\n"
        )
    texto += (
        f"⏳ Contando tu tiempo a {valor_hora} €/hora, el barrio con menor **coste real** es "
        f"**{mejor['nombre']}**: {mejor['coste_real']:.0f} €/mes entre alquiler y tiempo."
    )
    return texto


def recomendados(para_quien, habitaciones, presupuesto, m2, coords, aviso, max_minutos,
                 valor_hora, usar_2026, valores):
    pesos = dict(zip(INDICES, valores))
    if sum(pesos.values()) == 0:
        return "<p>Sube al menos uno de los deslizadores de «Lo que te importa».</p>", pd.DataFrame(), aviso

    compartir = es_compartido(para_quien)
    dividir = dividir_entre(para_quien, habitaciones)
    minutos = minutos_hasta(*coords) if coords else None
    res = recomendar(presupuesto, m2, pesos, minutos=minutos, max_minutos=max_minutos,
                     valor_hora=valor_hora, usar_2026=usar_2026, dividir_entre=dividir)
    if res.empty:
        return (
            "<p>No hay barrios que cumplan todo a la vez. Prueba a subir el presupuesto, "
            "bajar los metros o aceptar más minutos de trayecto.</p>",
            pd.DataFrame(), aviso,
        )

    tabla = res.drop(columns="geometry").copy()
    if coords:
        tabla["como_llegar"] = tabla["cod_barrio"].map(
            lambda c: f"[Ver ruta]({enlace_google_maps(c, coords)})"
        )
    texto_alquiler = "Alquiler por habitación (€)" if compartir else "Alquiler del piso (€)"
    tabla = (
        tabla.drop(columns="cod_barrio")
        .rename(columns={
            "nombre": "Barrio", "distrito": "Distrito", "puntuacion": "Puntuación",
            "alquiler_estimado": texto_alquiler, "minutos_trabajo": "Minutos de trayecto",
            "horas_ano": "Horas al año en transporte", "coste_real": "Coste real (€/mes)",
            "por_que": "Por qué", "dist_tren_m": "Tren más cercano (m)", "como_llegar": "Cómo llegar",
        })
        .astype(str)
    )

    partes = [aviso, f"### ⭐ Tus {len(res)} mejores barrios\n*Mira su ficha completa en la pestaña 🏘️.*"]
    if compartir:
        partes.append(
            f"🎓 **Precio por habitación** = alquiler de un piso de {m2:.0f} m² ÷ {dividir} habitaciones. "
            "Es orientativo: una habitación suelta suele salir algo más cara (muebles, gastos, gestión)."
        )
    partes.append(resumen_coste(res, valor_hora))
    return mapa_recomendacion(res, coords), tabla, "\n\n".join(t for t in partes if t)


def tiempos_desde_barrios(coords, nombre_trabajo, aviso, modo_texto, m2, dividir, usar_2026):
    modo = MODOS[modo_texto]
    d = B_WGS84.copy()
    d["minutos"] = d["cod_barrio"].map(minutos_hasta(*coords, modo=modo))
    d["color"] = d["minutos"].apply(lambda x: color_por_franja(x, FRANJAS, 90))
    d["minutos_txt"] = d["minutos"].apply(texto_minutos)

    resumen = (
        f"### ⏱️ Hasta {nombre_trabajo}, {modo_texto.lower()}\n"
        f"**{(d['minutos'] <= 15).sum()}** barrios a menos de 15 min · "
        f"**{(d['minutos'] <= 30).sum()}** a menos de 30 · "
        f"**{(d['minutos'] <= 45).sum()}** a menos de 45 (de 131)."
    )
    fiables = d[(d["minutos"] <= 30) & (d["n_viviendas"] >= MIN_VIVIENDAS)]
    if not fiables.empty:
        barato = fiables.loc[fiables["eur_m2"].idxmin()]
        resumen += (
            f"\n\n💡 El barrio más barato a menos de 30 minutos es "
            f"**{nombre_visible(barato['barrio'])}**: {barato['eur_m2']:.1f} €/m² y {barato['minutos']:.0f} min."
        )
    if modo == "coche":
        resumen += "\n\n*En coche, sin tráfico: en hora punta los tiempos reales pueden ser bastante mayores.*"
    if aviso:
        resumen = f"{aviso}\n\n{resumen}"

    col = columna_precio(usar_2026)
    cerca = d[(d["minutos"] <= 45) & (d["n_viviendas"] >= MIN_VIVIENDAS)].sort_values("minutos")
    texto_alquiler = "Alquiler por habitación (€)" if dividir > 1 else "Alquiler del piso (€)"
    tabla = pd.DataFrame({
        "Barrio": cerca["barrio"].map(nombre_visible),
        "Distrito": cerca["distrito"],
        "Minutos": cerca["minutos"].round(0).astype(int),
        "€/m²": cerca[col].round(1),
        texto_alquiler: (cerca[col] * m2 / dividir).round(0).astype(int),
    })
    mapa = mapa_coloreado(d, ["barrio", "distrito", "minutos_txt"], ["Barrio", "Distrito", modo_texto], coords)
    return leyenda(FRANJAS, "Más de 90 min") + mapa, tabla, resumen


def encontrar(vista, modo_texto, para_quien, habitaciones, presupuesto, m2, zona, direccion,
              usar_2026, max_minutos, valor_hora, *valores):
    coords, nombre_trabajo, aviso, ok = resolver_trabajo(zona, direccion)
    if not ok:
        return "", pd.DataFrame(), aviso
    if vista == VISTA_TIEMPOS:
        if coords is None:
            return ("", pd.DataFrame(),
                    "👤 Para ver los tiempos, elige **dónde trabajas o estudias** arriba, en *Tus datos*.")
        return tiempos_desde_barrios(coords, nombre_trabajo, aviso, modo_texto, m2,
                                     dividir_entre(para_quien, habitaciones), usar_2026)
    return recomendados(para_quien, habitaciones, presupuesto, m2, coords, aviso, max_minutos,
                        valor_hora, usar_2026, valores)


def cambiar_vista(vista):
    return gr.Radio(visible=vista == VISTA_TIEMPOS)


# =====================================================================================
# 🏘️ FICHA DE BARRIO
# =====================================================================================
def _modelo_fiable(d):
    return d["diferencia_pct"].notna() & (d["n_viviendas"] >= MIN_VIVIENDAS) & (d["n_secciones"] >= 3)


def texto_modelo(fila):
    """Veredicto del modelo de precio (LightGBM + SHAP) para un barrio."""
    if not _modelo_fiable(fila.to_frame().T).iloc[0]:
        return "*No hay datos suficientes en este barrio para compararlo con el modelo.*"
    dif = fila["diferencia_pct"]
    if dif <= -0.03:
        veredicto = f"🟢 **Un {abs(dif):.0%} más barato** de lo que cabría esperar por lo que ofrece."
        lectura = ("Puede ser una buena oportunidad... o tener algo que el modelo no ve "
                   "(viviendas más antiguas, menos renta, ruido). Merece la pena visitarlo.")
    elif dif >= 0.03:
        veredicto = f"🔴 **Un {dif:.0%} más caro** de lo que cabría esperar por lo que ofrece."
        lectura = ("Aquí se paga un extra por cosas que el modelo no mide: el tipo de vivienda "
                   "(chalets, urbanizaciones), la tranquilidad o el prestigio de la zona.")
    else:
        veredicto = "🟡 **Cuesta lo esperado** para lo que ofrece."
        lectura = "Su precio encaja con su transporte, servicios y ocio."
    return (
        f"{veredicto}\n"
        f"- Precio real **{fila['eur_m2']:.1f} €/m²** · según lo que ofrece **{fila['eur_m2_modelo']:.1f} €/m²**\n"
        f"- Lo que más pesa en su precio: {fila['motivos_precio']}\n\n{lectura}"
    )


def mapa_ficha(nombres, coords):
    m = mapa_base()
    folium.GeoJson(
        B_WGS84[["barrio", "geometry"]].to_json(),
        style_function=lambda f: {"fillColor": "#94a3b8", "color": "#94a3b8", "weight": 0.5, "fillOpacity": 0.05},
        tooltip=folium.GeoJsonTooltip(fields=["barrio"], aliases=["Barrio"]),
    ).add_to(m)
    seleccion = B_WGS84[B_WGS84["barrio"].isin([NOMBRE_A_BARRIO[n] for n in nombres])]
    for (_, f), color in zip(seleccion.iterrows(), ["#f97316", "#7c3aed"]):
        folium.GeoJson(
            f["geometry"].__geo_interface__,
            style_function=lambda _, c=color: {"fillColor": c, "color": c, "weight": 3, "fillOpacity": 0.35},
            tooltip=nombre_visible(f["barrio"]),
        ).add_to(m)
    marcar_trabajo(m, coords)
    return a_iframe(m, limites_de(seleccion, 0.01), alto=520)


def radar(nombres, coords, tiempos_tp):
    etiquetas = {k: ETIQUETAS[k].capitalize() for k in INDICES}
    if coords:
        etiquetas["transporte"] = "Cerca de tu trabajo"
    ejes = [etiquetas[k] for k in INDICES]
    fig = go.Figure()
    for nombre, color in zip(nombres, ["#f97316", "#7c3aed"]):
        fila = fila_barrio(nombre)
        valores = {k: fila[f"idx_{k}"] for k in INDICES}
        if coords:
            mn = tiempos_tp.get(fila["cod_barrio"])
            valores["transporte"] = 0 if pd.isna(mn) else float(idx_transporte_trabajo(pd.Series([mn])).iloc[0])
        r = [valores[k] * 100 for k in INDICES]
        fig.add_trace(go.Scatterpolar(
            r=r + [r[0]], theta=ejes + [ejes[0]], fill="toself", name=nombre,
            line={"color": color, "width": 3}, opacity=0.65,
        ))
    fig.update_layout(
        title="Su perfil (0 = de los peores de Madrid, 100 = de los mejores)",
        polar={"radialaxis": {"visible": True, "range": [0, 100]}},
        showlegend=True, height=460, margin={"l": 60, "r": 60, "t": 60, "b": 40},
        legend={"orientation": "h", "y": -0.1}, font={"family": "Poppins, sans-serif"},
    )
    return fig


def grafico_evolucion(nombres):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=SERIE_MADRID.index, y=SERIE_MADRID.values, name="Madrid (media)",
                             line={"color": "#0f172a", "width": 4}))
    for nombre, color in zip(nombres, ["#f97316", "#7c3aed", "#0891b2", "#16a34a", "#db2777"]):
        fila = fila_barrio(nombre)
        serie = EVOLUCION[EVOLUCION["cod_barrio"] == fila["cod_barrio"]].sort_values("ano")
        fig.add_trace(go.Scatter(x=serie["ano"], y=serie["eur_m2"], mode="lines+markers", name=nombre,
                                 line={"width": 3, "color": color}))
        if pd.notna(fila["eur_m2_estimado_2026"]) and not serie.empty:
            fig.add_trace(go.Scatter(
                x=[serie["ano"].iloc[-1], 2026], y=[serie["eur_m2"].iloc[-1], fila["eur_m2_estimado_2026"]],
                mode="lines", line={"dash": "dot", "color": color}, showlegend=False,
            ))
    fig.update_layout(
        title="Evolución del alquiler (€/m² al mes; puntos = estimación 2026)", height=460,
        legend={"orientation": "h", "y": -0.2}, margin={"l": 40, "r": 20, "t": 60, "b": 40},
        font={"family": "Poppins, sans-serif"},
    )
    return fig


def bloque_precio(nombre, m2, dividir, usar_2026, sueldo):
    fila = fila_barrio(nombre)
    col = columna_precio(usar_2026)
    ano = 2026 if usar_2026 else ANO_ULTIMO
    alquiler = fila[col] * m2 / dividir
    que = f"por habitación (piso de {m2:.0f} m² ÷ {dividir})" if dividir > 1 else f"por un piso de {m2:.0f} m²"
    texto = f"**{fila[col]:.1f} €/m²** ({ano}) → unos **{euros(alquiler)} al mes** {que}"
    r = rango_precio(fila["cod_barrio"], m2, usar_2026)
    if pd.notna(r["p25"]) and pd.notna(r["p75"]):
        texto += f"\n- Lo habitual en el barrio: entre **{euros(r['p25'] / dividir)} y {euros(r['p75'] / dividir)}**"
    if pd.notna(fila[COL_SUBIDA]):
        texto += f"\n- Ha subido un **{fila[COL_SUBIDA]:+.0%}** entre {ANO_BASE} y {ANO_ULTIMO}"
    if sueldo and sueldo > 0:
        esfuerzo = alquiler / sueldo * 100
        icono = "🟢" if esfuerzo <= 30 else "🟡" if esfuerzo <= 35 else "🔴"
        texto += f"\n- {icono} Supondría el **{esfuerzo:.0f} %** de tu sueldo neto"
    if fila["n_viviendas"] < MIN_VIVIENDAS:
        texto += "\n\n⚠️ *Pocos contratos registrados: tómalo con cautela.*"
    return texto


def bloque_trabajo(cod, coords, nombre_trabajo):
    filas = ["| ¿Cómo? | Tiempo | Ruta |", "|---|---|---|"]
    for texto, modo in MODOS.items():
        mn = minutos_hasta(*coords, modo=modo).get(cod)
        filas.append(f"| {texto} | **{texto_minutos(mn)}** | [Google Maps]({enlace_google_maps(cod, coords, modo)}) |")
    return f"#### 💼 Hasta {nombre_trabajo}\n" + "\n".join(filas)


def bloque_cerca(cod, tipos=None):
    if LUGARES.empty:
        return ""
    tipos = tipos or TIPOS_FICHA
    lat, lon = PUNTO_BARRIO[cod]
    d = lugares_cerca(lat, lon, RADIO_FICHA, tipos)
    cuenta = d["tipo"].value_counts()
    partes = [f"{t.split(' ')[0]} **{cuenta.get(t, 0)}** {t.split(' ', 1)[1].lower()}" for t in tipos]
    return (f"#### 🧭 Qué tiene cerca (a {RADIO_FICHA} m de su centro)\n" + " · ".join(partes))


NO2_MEDIANA = B["no2"].median()


def bloque_calidad(fila):
    if pd.isna(fila.get("no2")):
        return ""
    def nota(idx):
        return "🟢" if idx >= 0.66 else "🟡" if idx >= 0.33 else "🔴"
    dif_no2 = fila["no2"] / NO2_MEDIANA - 1
    return (
        f"#### 🌿 Calidad de vida · {fila['idx_calidad_vida'] * 100:.0f}/100\n"
        f"- {nota(fila['idx_aire'])} **Aire:** {fila['no2']:.1f} µg/m³ de NO₂ de media "
        f"({dif_no2:+.0%} respecto a la mediana de Madrid)\n"
        f"- {nota(fila['idx_verde'])} **Verde:** {fila['pct_verde']:.0%} del barrio son parques · "
        f"parque a ~{fila['dist_parque_m']:.0f} m · uno grande (+10 ha) a ~{fila['dist_parque_grande_m']:.0f} m\n"
        f"- {nota(fila['idx_silencio'])} **Tráfico:** gran vía a ~{fila['dist_gran_via_m']:.0f} m · "
        f"{fila['pct_cerca_via']:.0%} del barrio a menos de 100 m de una\n"
        "\n*Aire estimado a partir de 23 estaciones (error medio ±3,7 µg/m³); el ruido se aproxima "
        "por la cercanía a grandes vías.*"
    )


def bloque_turismo(fila):
    if pd.isna(fila.get("n_vut")):
        return ""
    p = fila["vut_por_100_alquiler"]
    icono = "🔴" if p >= 10 else "🟠" if p >= 3 else "🟡" if p >= 1 else "🟢"
    texto = (f"#### 🏨 Pisos turísticos\n{icono} **{fila['n_vut']:.0f}** con licencia · "
             f"**{p:.1f}** por cada 100 pisos de alquiler residencial")
    if p >= 10:
        texto += "\n\n*Uno de los barrios con más presión turística de Madrid.*"
    return texto


def bloque_gemelos(fila):
    gemelos = fila["gemelos"]
    if fila["nombre_tipo"] is None or pd.isna(fila["nombre_tipo"]) or gemelos is None or len(gemelos) == 0:
        return ""
    lineas = [f"#### 🧩 Barrios parecidos\nEs un barrio de tipo **{fila['nombre_tipo']}**. "
              "Los que más se le parecen por lo que ofrecen (sin contar el precio):"]
    for cod, parecido in zip(gemelos, fila["parecidos"]):
        dif = COD_A_PRECIO[cod] / fila["eur_m2"] - 1
        icono = "🟢" if dif <= -0.05 else "🔴" if dif >= 0.05 else "🟡"
        lineas.append(f"- **{COD_A_NOMBRE[cod]}** · {parecido} % parecido · {COD_A_PRECIO[cod]:.1f} €/m² "
                      f"{icono} {dif:+.0%}")
    return "\n".join(lineas)


def ficha(nombre, otro, para_quien, habitaciones, m2, zona, direccion, usar_2026, sueldo):
    coords, nombre_trabajo, aviso, ok = resolver_trabajo(zona, direccion)
    if not ok:
        coords = None
    dividir = dividir_entre(para_quien, habitaciones)
    nombres = [nombre] + ([otro] if otro and otro != NINGUNO and otro != nombre else [])

    columnas = []
    for n in nombres:
        fila = fila_barrio(n)
        partes = [
            f"## {n}\n*{fila['distrito']}*",
            "#### 💶 Precio\n" + bloque_precio(n, m2, dividir, usar_2026, sueldo),
            "#### 🤖 ¿Caro o barato para lo que ofrece?\n" + texto_modelo(fila),
            bloque_calidad(fila),
            bloque_turismo(fila),
            bloque_gemelos(fila),
        ]
        if coords:
            partes.append(bloque_trabajo(fila["cod_barrio"], coords, nombre_trabajo))
        partes.append(bloque_cerca(fila["cod_barrio"]))
        columnas.append("\n\n".join(p for p in partes if p))

    if not coords:
        nota = "👤 Elige **dónde trabajas** en *Tus datos* para ver cuánto tardarías desde aquí."
    else:
        nota = aviso
    texto_a = (nota + "\n\n" if nota else "") + columnas[0]
    texto_b = columnas[1] if len(columnas) > 1 else ""

    tiempos_tp = minutos_hasta(*coords) if coords else {}
    return (
        texto_a, gr.Markdown(texto_b, visible=bool(texto_b)),
        mapa_ficha(nombres, coords), radar(nombres, coords, tiempos_tp), grafico_evolucion(nombres),
    )


# =====================================================================================
# 🏡 UN PISO CONCRETO
# =====================================================================================
def mapa_casa(casa, trabajo, radio, d):
    m = mapa_base()
    folium.Circle(casa, radius=radio, color="#f97316", weight=2, fill=True, fill_opacity=0.06).add_to(m)
    for tipo, sub in d.groupby("tipo", sort=False):
        for _, p in sub.head(MAX_EN_MAPA).iterrows():
            folium.CircleMarker(
                [p["lat"], p["lon"]], radius=6, color="white", weight=1,
                fill=True, fill_color=COLOR_TIPO[tipo], fill_opacity=0.95,
                tooltip=f"{tipo} · {p['nombre']} · {p['min_andando']} min andando",
            ).add_to(m)
    folium.Marker(casa, tooltip="El piso", icon=folium.Icon(color="green", icon="home", prefix="fa")).add_to(m)
    marcar_trabajo(m, trabajo)

    lat, lon = casa
    dlat = radio / 111_000 * 1.15
    dlon = dlat / max(0.1, math.cos(math.radians(lat)))
    return a_iframe(m, [[lat - dlat, lon - dlon], [lat + dlat, lon + dlon]])


def veredicto_precio(nombre, m2, precio, usar_2026):
    """¿El precio del anuncio es normal para el barrio? (percentiles de los contratos reales)."""
    r = rango_precio(BARRIO_A_COD[NOMBRE_A_BARRIO[nombre]], m2, usar_2026)
    if pd.isna(r["p25"]) or pd.isna(r["p75"]):
        return f"No tenemos suficientes datos de precios en **{nombre}** para valorar el anuncio."
    if precio < r["p25"]:
        veredicto = "🟢 **Barato para la zona**: más barato que el 75 % de los contratos del barrio."
    elif precio <= r["mediana"]:
        veredicto = "🟢 **Precio normal, tirando a barato**: por debajo del precio típico del barrio."
    elif precio <= r["p75"]:
        veredicto = "🟡 **Precio normal, tirando a caro**: por encima del típico, pero dentro de lo habitual."
    elif precio <= r["p75"] * 1.15:
        veredicto = "🟠 **Caro**: más caro que el 75 % de los contratos del barrio."
    else:
        veredicto = "🔴 **Muy caro**: bastante por encima de lo que se paga en el barrio."
    dif = precio / r["mediana"] - 1
    texto = (
        f"### 💶 ¿Te están cobrando de más?\n{veredicto}\n"
        f"- Anuncio: **{euros(precio)}/mes** ({precio / m2:.1f} €/m²), un **{dif:+.0%}** respecto al precio típico\n"
        f"- En {nombre}, la mitad de los contratos de {m2:.0f} m² están entre "
        f"**{euros(r['p25'])} y {euros(r['p75'])}**"
    )
    if not r["fiable"]:
        texto += "\n\n⚠️ *Este barrio tiene pocos contratos registrados: tómalo con cautela.*"
    return texto + ("\n\n*Referencia: el precio también depende del estado, la planta, si está amueblado... "
                    "Los datos son de contratos declarados, no de anuncios.*")


def piso(direccion_casa, precio, m2_piso, radio, tipos, zona, direccion_trabajo, usar_2026):
    vacio = pd.DataFrame()
    if not direccion_casa or not direccion_casa.strip():
        return "", "Escribe la dirección del piso.", "", vacio
    r = geocodificar(direccion_casa)
    if r is None:
        return "", f"⚠️ No hemos encontrado «{direccion_casa}». Prueba con calle, número y barrio.", "", vacio
    lat, lon, encontrada = r
    if not dentro_de_madrid(lat, lon):
        return "", f"⚠️ «{encontrada}» está fuera del municipio de Madrid. Por ahora solo cubrimos Madrid capital.", "", vacio
    casa = (lat, lon)

    # ---- El piso: barrio, precio y trayecto al trabajo
    fila = barrio_de(lat, lon)
    partes = [f"📍 *{encontrada}*"]
    if fila is not None:
        nombre = nombre_visible(fila["barrio"])
        partes.append(f"🏘️ Barrio de **{nombre}** ({fila['distrito']}) · "
                      f"{fila['eur_m2']:.1f} €/m² · *ficha completa en la pestaña 🏘️*")
        if precio and precio > 0 and m2_piso and m2_piso > 0:
            partes.append(veredicto_precio(nombre, m2_piso, precio, usar_2026))

    coords_trabajo, nombre_trabajo, aviso, ok = resolver_trabajo(zona, direccion_trabajo)
    if not ok:
        partes.append(aviso)
        coords_trabajo = None
    elif coords_trabajo:
        tiempos, dist = trayecto(casa, coords_trabajo)
        filas = ["| ¿Cómo? | Tiempo aprox. | Ruta exacta |", "|---|---|---|"]
        for texto, modo in MODOS.items():
            filas.append(f"| {texto} | **{texto_minutos(tiempos[modo])}** | "
                         f"[Google Maps]({enlace_ruta(casa, coords_trabajo, modo)}) |")
        bloque = (f"### 🏠 → 💼 Hasta {nombre_trabajo}\n"
                  f"A **{dist / 1000:.1f} km** en línea recta.\n\n" + "\n".join(filas))
        mn_tp = tiempos["transporte"]
        if mn_tp is not None and pd.notna(mn_tp):
            bloque += (f"\n\n⏳ En transporte público, unas **{mn_tp * 2 * DIAS_LABORABLES / 60:.0f} horas al año** "
                       f"(ida y vuelta, {DIAS_LABORABLES} días laborables).")
        bloque += "\n\n*Tiempos desde el barrio, un martes a las 8:30; Google Maps da la ruta puerta a puerta.*"
        partes.append(bloque)
    texto_piso = "\n\n".join(partes)

    # ---- Lo que hay alrededor
    if LUGARES.empty:
        return "", texto_piso, "⚠️ Faltan los datos de lugares: ejecuta `python scripts/preparar_lugares.py`.", vacio
    tipos = [t for t in TIPOS_LUGAR if t in (tipos or [])]
    if not tipos:
        return (mapa_casa(casa, coords_trabajo, radio, lugares_cerca(lat, lon, radio, ["-"])),
                texto_piso, "Marca al menos un tipo de lugar.", vacio)
    d = lugares_cerca(lat, lon, radio, tipos)

    min_radio = radio * FACTOR_RODEO / VELOCIDAD_A_PIE
    lineas = [f"### 🧭 A menos de {radio:,} m (~{min_radio:.0f} min andando)".replace(",", ".")]
    for tipo in tipos:
        sub = d[d["tipo"] == tipo]
        if sub.empty:
            lineas.append(f"- {tipo}: *ninguno tan cerca*")
            continue
        con_nombre = sub[sub["nombre"] != "Sin nombre"]
        p = (con_nombre if not con_nombre.empty else sub).iloc[0]
        lineas.append(f"- **{tipo}: {len(sub)}** · el más cercano, *{p['nombre']}*, a {p['min_andando']} min "
                      f"([ruta]({enlace_ruta(casa, (p['lat'], p['lon']))}))")
    lineas.append("\n*Andando: línea recta + 30 %. Datos del censo de locales del Ayuntamiento de Madrid "
                  "y de © OpenStreetMap.*")

    tabla = d.groupby("tipo", sort=False).head(MAX_EN_TABLA).copy()
    tabla["orden"] = tabla["tipo"].map({t: i for i, t in enumerate(tipos)})
    tabla = tabla.sort_values(["orden", "dist_m"])
    tabla = pd.DataFrame({
        "Tipo": tabla["tipo"],
        "Nombre": tabla["nombre"],
        "Distancia": tabla["dist_m"].map(lambda m: f"{m:.0f} m"),
        "Andando": tabla["min_andando"].map(lambda m: f"{m} min"),
        "Cómo llegar": [f"[Ver ruta]({enlace_ruta(casa, (a, b))})" for a, b in zip(tabla["lat"], tabla["lon"])],
    })
    return mapa_casa(casa, coords_trabajo, radio, d), texto_piso, "\n".join(lineas), tabla


# =====================================================================================
# 📊 MADRID EN DATOS
# =====================================================================================
def mapa_modelo():
    d = B_WGS84.copy()
    d["dif"] = (d["diferencia_pct"] * 100).where(_modelo_fiable(d))
    d["color"] = d["dif"].apply(lambda x: color_por_franja(x, FRANJAS_MODELO, 1000))
    d["real_txt"] = d["eur_m2"].map(lambda x: f"{x:.1f} €/m²")
    d["modelo_txt"] = d["eur_m2_modelo"].map(lambda x: "—" if pd.isna(x) else f"{x:.1f} €/m²")
    d["dif_txt"] = d["dif"].map(lambda x: "sin datos fiables" if pd.isna(x) else f"{x:+.0f} %")
    mapa = mapa_coloreado(d, ["barrio", "real_txt", "modelo_txt", "dif_txt"],
                          ["Barrio", "Precio real", "Según lo que ofrece", "Diferencia"])

    fiables = B[_modelo_fiable(B)].assign(
        Barrio=lambda x: x["barrio"].map(nombre_visible),
        Distrito=lambda x: x["distrito"],
        **{
            "€/m² real": lambda x: x["eur_m2"].round(1),
            "€/m² por lo que ofrece": lambda x: x["eur_m2_modelo"].round(1),
            "Diferencia": lambda x: (x["diferencia_pct"] * 100).round(0).astype(int).astype(str) + " %",
        },
    )
    cols = ["Barrio", "Distrito", "€/m² real", "€/m² por lo que ofrece", "Diferencia"]
    return (leyenda(FRANJAS_MODELO, "Sin datos fiables") + mapa,
            fiables.nsmallest(10, "diferencia_pct")[cols], fiables.nlargest(10, "diferencia_pct")[cols])


def mapa_tipos():
    d = B_WGS84.copy()
    d["color"] = d["nombre_tipo"].map(lambda t: TIPOS_BARRIO.get(t, (COLOR_GRIS, ""))[0])
    d["tipo_txt"] = d["nombre_tipo"].fillna("—")
    d["precio_txt"] = d["eur_m2"].map(lambda x: f"{x:.1f} €/m²")
    mapa = mapa_coloreado(d, ["barrio", "tipo_txt", "precio_txt"], ["Barrio", "Tipo", "Precio"])
    franjas = [(0, t, c) for t, (c, _) in TIPOS_BARRIO.items()]
    filas = []
    for t, (_, desc) in TIPOS_BARRIO.items():
        sub = B[B["nombre_tipo"] == t]
        if sub.empty:
            continue
        ejemplos = ", ".join(sub.nlargest(4, "n_viviendas")["barrio"].map(nombre_visible))
        filas.append(f"**{t}** · {len(sub)} barrios · {sub['eur_m2'].median():.1f} €/m² de mediana  \n"
                     f"{desc}  \n*Por ejemplo: {ejemplos}.*")
    texto = "\n\n".join(filas) + (
        "\n\n*Agrupados con K-Means según lo que ofrece cada barrio (transporte, ocio, cultura, salud, "
        "familia, deporte, tranquilidad y comercio), sin usar el precio. Aun así, los tipos salen ordenados "
        "por precio: buena señal de que tienen sentido. Ojo: los barrios de Madrid no forman grupos cerrados, "
        "sino un continuo, así que muchos están a medio camino entre dos tipos.*"
    )
    return leyenda(franjas, "Sin datos") + mapa, texto


CAPAS_CALIDAD = {
    "🌿 Calidad de vida (todo)": "idx_calidad_vida",
    "🌫️ Aire limpio": "idx_aire",
    "🌳 Zonas verdes": "idx_verde",
    "🔇 Lejos del tráfico": "idx_silencio",
}
FRANJAS_CALIDAD = [
    (0.2, "Muy baja", "#d73027"), (0.4, "Baja", "#fc8d59"), (0.6, "Media", "#fee08b"),
    (0.8, "Alta", "#91cf60"), (1.0, "Muy alta", "#1a9850"),
]


def mapa_calidad(capa):
    col = CAPAS_CALIDAD[capa]
    d = B_WGS84.copy()
    d["color"] = d[col].apply(lambda x: color_por_franja(x, FRANJAS_CALIDAD, 1))
    d["nota_txt"] = d[col].map(lambda x: "—" if pd.isna(x) else f"{x * 100:.0f}/100")
    d["no2_txt"] = d["no2"].map(lambda x: "—" if pd.isna(x) else f"{x:.1f} µg/m³")
    d["verde_txt"] = d["pct_verde"].map(lambda x: "—" if pd.isna(x) else f"{x:.0%}")
    mapa = mapa_coloreado(d, ["barrio", "nota_txt", "no2_txt", "verde_txt"],
                          ["Barrio", capa, "NO₂", "Superficie verde"])
    orden = B.dropna(subset=[col]).sort_values(col)
    mejores = ", ".join(orden.tail(5)["barrio"].map(nombre_visible)[::-1])
    peores = ", ".join(orden.head(5)["barrio"].map(nombre_visible))
    corr = B[col].corr(B["eur_m2"])
    texto = (
        f"**🟢 Mejores:** {mejores}\n\n**🔴 Peores:** {peores}\n\n"
        f"📊 Relación con el precio del alquiler: **{corr:+.2f}**. "
        + ("En Madrid se paga por estar en el centro, no por respirar mejor: los barrios céntricos y caros "
           "tienen más tráfico y menos verde." if corr < -0.1 else
           "Los barrios con mejor puntuación aquí tienden a ser algo más caros." if corr > 0.1 else
           "Apenas tiene relación con el precio.")
        + "\n\n*Aire: NO₂ medio de 2025 interpolado (IDW) desde 23 estaciones del Ayuntamiento; error medio "
          "±3,7 µg/m³, así que las diferencias pequeñas entre barrios vecinos no son fiables. Verde: parques de "
          "OpenStreetMap (con la Casa de Campo). Tráfico: cercanía a autopistas y avenidas principales, "
          "como aproximación del ruido.*"
    )
    return leyenda(FRANJAS_CALIDAD, "Sin datos") + mapa, texto


FRANJAS_TURISMO = [
    (0.5, "Menos de 0,5", "#1a9850"), (1, "0,5–1", "#91cf60"), (3, "1–3", "#fee08b"),
    (10, "3–10", "#fc8d59"), (1000, "Más de 10", "#d73027"),
]


def mapa_turismo():
    d = B_WGS84.copy()
    d["color"] = d["vut_por_100_alquiler"].apply(lambda x: color_por_franja(x, FRANJAS_TURISMO, 1000))
    d["n_txt"] = d["n_vut"].map(lambda x: "—" if pd.isna(x) else f"{x:.0f}")
    d["p_txt"] = d["vut_por_100_alquiler"].map(lambda x: "—" if pd.isna(x) else f"{x:.1f}")
    mapa = mapa_coloreado(d, ["barrio", "n_txt", "p_txt"],
                          ["Barrio", "Pisos turísticos con licencia", "Por cada 100 de alquiler"])
    total = B["n_vut"].sum()
    orden = B["n_vut"].sort_values(ascending=False)
    n_mitad = int((orden.cumsum() / total <= 0.5).sum() + 1)
    top = B.nlargest(5, "n_vut")
    fiables = B[B["n_viviendas"] >= MIN_VIVIENDAS].dropna(subset=["vut_por_100_alquiler", COL_SUBIDA])
    c_precio = fiables["vut_por_100_alquiler"].corr(fiables["eur_m2"], method="spearman")
    c_subida = fiables["vut_por_100_alquiler"].corr(fiables[COL_SUBIDA], method="spearman")
    texto = (
        f"### 🏨 {total:,.0f} pisos turísticos con licencia\n".replace(",", ".")
        + f"**La mitad está en solo {n_mitad} barrios de 131:** "
        + ", ".join(f"{nombre_visible(r['barrio'])} ({r['n_vut']:.0f})" for _, r in top.iterrows()) + ".\n\n"
        f"📊 Relación con el **precio** del alquiler: **{c_precio:+.2f}** · con lo que ha **subido** "
        f"({ANO_BASE}–{ANO_ULTIMO}): **{c_subida:+.2f}**.\n\n"
        "Los pisos turísticos se concentran donde el alquiler ya era caro (el centro), pero a nivel de barrio "
        "**no se ve** que donde hay más hayan subido más los alquileres: lo que más ha subido es el sur, con "
        "muy pocos. Eso no descarta que influyan: el efecto puede repartirse por toda la ciudad (si el centro "
        "se llena de turistas, la gente busca piso en otros barrios), y entre medias hubo una pandemia.\n\n"
        "*Solo cuenta los pisos turísticos **con licencia** del censo de locales del Ayuntamiento de Madrid: "
        "los anunciados sin licencia no aparecen.*"
    )
    return leyenda(FRANJAS_TURISMO, "Sin datos") + mapa, texto


def calcular_asequibilidad(sueldo, porcentaje, para_quien, habitaciones, m2, usar_2026):
    if not sueldo or sueldo <= 0:
        return "", "👤 Escribe tu **sueldo neto mensual** arriba, en *Tus datos*."
    dividir = dividir_entre(para_quien, habitaciones)
    tope = sueldo * porcentaje / 100
    d = asequibilidad(sueldo, m2, usar_2026)
    d["alquiler"] = (d["alquiler"] / dividir).round(0)
    d["esfuerzo"] = (d["alquiler"] / sueldo * 100).round(0)
    d = d.sort_values("esfuerzo")
    caben = d[d["esfuerzo"] <= porcentaje]

    que = f"una habitación (piso de {m2} m² ÷ {dividir})" if dividir > 1 else f"un piso de {m2} m²"
    texto = (
        f"Con **{euros(sueldo)} netos al mes** y como mucho el **{porcentaje} %** para el alquiler, "
        f"tu tope es **{euros(tope)}/mes**. Para {que}, te caben **{len(caben)} de {len(d)} barrios**."
    )
    if not caben.empty:
        texto += "\n\n✅ Los más asequibles: " + ", ".join(
            f"{r['nombre']} ({euros(r['alquiler'])})" for _, r in caben.head(3).iterrows()) + "."
    texto += "\n\n⚠️ Los que más te costarían: " + ", ".join(
        f"{r['nombre']} (**{r['esfuerzo']:.0f} %**)" for _, r in d.nlargest(3, "esfuerzo").iterrows()) + "."
    texto += "\n\n*Lo habitual es no dedicar más de un 30–35 % del sueldo neto al alquiler.*"

    mapa_d = B_WGS84.merge(d[["cod_barrio", "alquiler", "esfuerzo"]], on="cod_barrio", how="left")
    mapa_d["color"] = mapa_d["esfuerzo"].apply(lambda x: color_por_franja(x, FRANJAS_ESFUERZO, 1000))
    mapa_d["alquiler_txt"] = mapa_d["alquiler"].apply(lambda x: "sin datos fiables" if pd.isna(x) else f"{x:.0f} €/mes")
    mapa_d["esfuerzo_txt"] = mapa_d["esfuerzo"].apply(lambda x: "—" if pd.isna(x) else f"{x:.0f} % del sueldo")
    mapa = mapa_coloreado(mapa_d, ["barrio", "alquiler_txt", "esfuerzo_txt"], ["Barrio", "Alquiler", "Esfuerzo"])
    return leyenda(FRANJAS_ESFUERZO, "Sin datos fiables") + mapa, texto


def ver_evolucion(nombres):
    nombres = nombres or []
    lineas = []
    for nombre in nombres:
        fila = fila_barrio(nombre)
        if pd.notna(fila[COL_SUBIDA]):
            linea = (f"- **{nombre}**: {fila['eur_m2']:.1f} €/m² en {ANO_ULTIMO}, **{fila[COL_SUBIDA]:+.0%}** "
                     f"en {ANO_ULTIMO - ANO_BASE} años ({fila['subida_anual']:+.1%} al año). "
                     f"Estimación 2026: ~{fila['eur_m2_estimado_2026']:.1f} €/m².")
            if fila["n_viviendas"] < MIN_VIVIENDAS:
                linea += " ⚠️ *Pocos contratos: dato poco fiable.*"
            lineas.append(linea)

    madrid_sub = SERIE_MADRID.loc[ANO_ULTIMO] / SERIE_MADRID.loc[ANO_BASE] - 1
    texto = (f"📈 En toda Madrid, el alquiler ha subido un **{madrid_sub:+.0%}** entre {ANO_BASE} y {ANO_ULTIMO}.\n\n"
             + "\n".join(lineas)
             + "\n\n*La estimación de 2026 (línea de puntos) prolonga la subida media de los últimos 5 años: "
               "es una extrapolación, no un dato real.*")

    fiables = B[B["n_viviendas"] >= MIN_VIVIENDAS].dropna(subset=[COL_SUBIDA])
    ranking = (
        fiables.nlargest(10, COL_SUBIDA)
        .assign(
            Barrio=lambda x: x["barrio"].map(nombre_visible),
            Distrito=lambda x: x["distrito"],
            **{
                f"Subida {ANO_BASE}–{ANO_ULTIMO}": lambda x: (x[COL_SUBIDA] * 100).round(0).astype(int).astype(str) + " %",
                f"€/m² {ANO_ULTIMO}": lambda x: x["eur_m2"].round(1),
            },
        )[["Barrio", "Distrito", f"Subida {ANO_BASE}–{ANO_ULTIMO}", f"€/m² {ANO_ULTIMO}"]]
    )
    return grafico_evolucion(nombres), texto, ranking


# =====================================================================================
# 🧳 MODO VACACIONAL
# =====================================================================================
MODO_LARGA = "🏠  Vivir · alquiler"
MODO_VAC = "🧳  Unos días · vacacional"

GRUPOS_VAC = {"👤 1-2 personas": "noche_1_2", "👨‍👩‍👦 3-4 personas": "noche_3_4", "👨‍👩‍👧‍👦 5 o más": "noche_5_mas"}
PERSONAS_GRUPO = {"noche_1_2": (1, 2), "noche_3_4": (3, 4), "noche_5_mas": (5, 100)}
PLANES_VAC = {"🏛️ Turismo y cultura": "idx_cultura", "🎉 Ocio y noche": "idx_ocio", "🌳 Tranquilidad": "idx_tranquilidad"}
MOTIVO_PLAN = {"idx_cultura": "mucha cultura cerca", "idx_ocio": "mucho ambiente", "idx_tranquilidad": "tranquilo"}
SOL = ZONAS_TRABAJO["Sol / Centro"]
MIN_ANUNCIOS = 10
TIPOS_TURISTA = [
    "🗿 Monumentos y lugares de interés", "🏛️ Museos", "🎭 Cines y teatros", "🍽️ Restaurantes",
    "🍺 Bares y cafeterías", "🌞 Terrazas", "🌳 Parques", "🚇 Metro, Cercanías y Metro Ligero",
    "🛒 Supermercados y mercados",
]
FRANJAS_NOCHE = [
    (100, "Menos de 100 €", "#1a9850"), (150, "100–150 €", "#91cf60"), (200, "150–200 €", "#fee08b"),
    (275, "200–275 €", "#fc8d59"), (100_000, "Más de 275 €", "#d73027"),
]
FRANJAS_NEGOCIO = [
    (1.5, "Menos de 1,5 veces", "#91cf60"), (2, "1,5–2 veces", "#fee08b"),
    (3, "2–3 veces", "#fc8d59"), (1000, "Más de 3 veces", "#d73027"),
]
NOTA_VAC = ("*Precios de anuncios activos de pisos enteros en Airbnb (Inside Airbnb, 17/09/2026, CC BY 4.0). "
            "Son orientativos: el precio cambia según la temporada y los días.*")
_MIN_SOL = {}


def minutos_a_sol(modo="transporte"):
    if modo not in _MIN_SOL:
        _MIN_SOL[modo] = minutos_hasta(*SOL, modo=modo)
    return _MIN_SOL[modo]


def cambiar_modo(modo):
    return gr.Column(visible=modo == MODO_LARGA), gr.Column(visible=modo == MODO_VAC)


def donde_alojarte(grupo, presupuesto, plan):
    col, col_plan = GRUPOS_VAC[grupo], PLANES_VAC[plan]
    d = B_WGS84.copy()
    d["precio"] = d[col].where(d["n_anuncios"] >= MIN_ANUNCIOS)
    d["min_sol"] = d["cod_barrio"].map(minutos_a_sol())
    d["color"] = d["precio"].apply(lambda x: color_por_franja(x, FRANJAS_NOCHE, 100_000))
    d["precio_txt"] = d["precio"].map(lambda x: "pocos anuncios" if pd.isna(x) else f"{x:.0f} €/noche")
    d["sol_txt"] = d["min_sol"].map(texto_minutos)
    mapa = mapa_coloreado(d, ["barrio", "precio_txt", "sol_txt"], ["Barrio", "Precio típico", "Hasta Sol (transporte)"],
                          coords=None)

    c = d[d["precio"] <= presupuesto].dropna(subset=["precio"]).copy()
    if c.empty:
        return leyenda(FRANJAS_NOCHE, "Pocos anuncios") + mapa, pd.DataFrame(), (
            f"Con **{presupuesto} €/noche** no hay barrios con precio típico por debajo para {grupo.split(' ', 1)[1]}. "
            "Prueba a subir el presupuesto.")
    holgura = ((presupuesto - c["precio"]) / presupuesto).clip(0, 0.5) / 0.5
    centro = (1 - (c["min_sol"].fillna(90) - 5) / 40).clip(0, 1)
    c["puntuacion"] = (100 * (0.35 * holgura + 0.35 * centro + 0.30 * c[col_plan])).round(1)

    def motivos(f):
        m = []
        if f["min_sol"] <= 20:
            m.append("cerca del centro")
        if f["precio"] <= presupuesto * 0.75:
            m.append("buen precio")
        if f[col_plan] >= 0.7:
            m.append(MOTIVO_PLAN[col_plan])
        return ", ".join(m) or "equilibrado"

    c = c.sort_values("puntuacion", ascending=False).head(10)
    tabla = pd.DataFrame({
        "Barrio": c["barrio"].map(nombre_visible),
        "Distrito": c["distrito"],
        "€/noche típico": c["precio"].round(0).astype(int),
        "Hasta Sol": c["min_sol"].map(texto_minutos),
        "Anuncios activos": c["n_anuncios"].astype(int),
        "Por qué": c.apply(motivos, axis=1),
        "Puntuación": c["puntuacion"],
    })
    cerca = d[(d["min_sol"] <= 20)].dropna(subset=["precio"])
    texto = f"### 🧳 Para {grupo.split(' ', 1)[1]}, con hasta {presupuesto} €/noche\n"
    texto += f"**{len(d[d['precio'] <= presupuesto])} barrios** tienen un precio típico dentro de tu presupuesto."
    if not cerca.empty:
        b = cerca.loc[cerca["precio"].idxmin()]
        texto += (f"\n\n💡 El más barato a menos de 20 min de Sol es **{nombre_visible(b['barrio'])}**: "
                  f"{b['precio']:.0f} €/noche y {b['min_sol']:.0f} min.")
    texto += "\n\n*Mira cualquiera en la pestaña 🏘️ Ficha vacacional.*\n\n" + NOTA_VAC
    return leyenda(FRANJAS_NOCHE, "Pocos anuncios") + mapa, tabla, texto


def ficha_vacacional(nombre, grupo):
    fila = fila_barrio(nombre)
    cod = fila["cod_barrio"]
    col = GRUPOS_VAC[grupo]
    partes = [f"## {nombre}\n*{fila['distrito']}*"]
    if pd.isna(fila["n_anuncios"]) or fila["n_anuncios"] < MIN_ANUNCIOS:
        partes.append(f"Hay **muy pocos pisos turísticos activos** en este barrio "
                      f"({0 if pd.isna(fila['n_anuncios']) else int(fila['n_anuncios'])}): no damos un precio típico.")
    else:
        precio = fila[col]
        texto = "#### 💶 Precio por noche\n"
        texto += (f"**{precio:.0f} €/noche** típico para {grupo.split(' ', 1)[1]}" if pd.notna(precio)
                  else f"Pocos anuncios para {grupo.split(' ', 1)[1]}")
        texto += (f"\n- Todos los pisos: lo habitual, entre **{fila['noche_p25']:.0f} y {fila['noche_p75']:.0f} €** "
                  f"(mediana {fila['noche_mediana']:.0f} €)\n"
                  f"- **{fila['n_anuncios']:.0f}** pisos turísticos activos · ocupados unas "
                  f"**{fila['ocupacion_noches']:.0f} noches al año**")
        partes.append(texto)
        partes.append(
            "#### 🏨 Alquiler turístico en el barrio\n"
            f"- Pisos con licencia (censo): **{0 if pd.isna(fila['n_vut']) else fila['n_vut']:.0f}**\n"
            f"- Anuncios que no indican número de registro: **{fila['pct_sin_registro']:.0%}**\n"
            f"- Un piso turístico ingresa ~**{fila['ingreso_mes']:,.0f} €/mes** en bruto, **{fila['veces_larga_estancia']:.1f} veces** "
            f"lo de un alquiler normal de 60 m² ({fila['alquiler_60m2']:,.0f} €)".replace(",", ".")
        )
    partes.append(bloque_trabajo(cod, SOL, "la Puerta del Sol"))
    partes.append(bloque_cerca(cod, TIPOS_TURISTA))
    partes.append(NOTA_VAC)
    return "\n\n".join(p for p in partes if p), mapa_ficha([nombre], None)


def _cerca_de(lat, lon, radio, personas):
    a = ANUNCIOS_VAC
    lo, hi = personas
    dx = (a["lon"] - lon) * 111_320 * math.cos(math.radians(lat))
    dy = (a["lat"] - lat) * 110_540
    dist = (dx ** 2 + dy ** 2) ** 0.5
    return a[(dist <= radio) & a["personas"].between(lo, hi)].assign(dist_m=dist)


def precio_direccion(direccion_vac, grupo, radio):
    if not direccion_vac or not direccion_vac.strip():
        return "", "Escribe una dirección o un sitio (por ejemplo, «Museo del Prado»)."
    r = geocodificar(direccion_vac)
    if r is None:
        return "", f"⚠️ No hemos encontrado «{direccion_vac}»."
    lat, lon, encontrada = r
    if not dentro_de_madrid(lat, lon):
        return "", f"⚠️ «{encontrada}» está fuera del municipio de Madrid."
    col = GRUPOS_VAC[grupo]
    d = _cerca_de(lat, lon, radio, PERSONAS_GRUPO[col])

    m = mapa_base()
    folium.Circle((lat, lon), radius=radio, color="#7c3aed", weight=2, fill=True, fill_opacity=0.05).add_to(m)
    for _, p in d.iterrows():
        folium.CircleMarker([p["lat"], p["lon"]], radius=5, color="white", weight=1, fill=True,
                            fill_color=color_por_franja(p["precio"], FRANJAS_NOCHE, 100_000), fill_opacity=0.9,
                            tooltip=f"{p['precio']:.0f} €/noche · {p['personas']:.0f} personas").add_to(m)
    folium.Marker((lat, lon), tooltip=encontrada, icon=folium.Icon(color="purple", icon="star", prefix="fa")).add_to(m)
    dlat = radio / 111_000 * 1.2
    dlon = dlat / max(0.1, math.cos(math.radians(lat)))
    mapa = leyenda(FRANJAS_NOCHE, "—") + a_iframe(m, [[lat - dlat, lon - dlon], [lat + dlat, lon + dlon]])

    texto = f"📍 *{encontrada}*\n\n"
    if len(d) < 5:
        texto += (f"Solo hay **{len(d)}** pisos turísticos activos para {grupo.split(' ', 1)[1]} a menos de {radio} m: "
                  "pocos para dar un precio fiable. Prueba con más distancia.")
    else:
        texto += (f"### 💶 Unos {d['precio'].median():.0f} €/noche\n"
                  f"Precio típico de **{len(d)} pisos** para {grupo.split(' ', 1)[1]} a menos de {radio} m. "
                  f"Lo habitual, entre **{d['precio'].quantile(0.25):.0f} y {d['precio'].quantile(0.75):.0f} €**.")
        fila = barrio_de(lat, lon)
        if fila is not None and pd.notna(fila[col]):
            dif = d["precio"].median() / fila[col] - 1
            texto += (f"\n\nEn el conjunto de **{nombre_visible(fila['barrio'])}** el típico es {fila[col]:.0f} €/noche "
                      f"({dif:+.0%} aquí).")
    mn = minutos_a_sol()
    fila = barrio_de(lat, lon)
    if fila is not None:
        texto += f"\n\n🚇 Hasta Sol en transporte público: **{texto_minutos(mn.get(fila['cod_barrio']))}** (desde el barrio)."
    return mapa, texto + "\n\n" + NOTA_VAC


def negocio_turistico():
    d = B_WGS84.copy()
    fiable = (d["n_anuncios"] >= 20) & (d["n_viviendas"] >= MIN_VIVIENDAS)
    d["veces"] = d["veces_larga_estancia"].where(fiable)
    d["color"] = d["veces"].apply(lambda x: color_por_franja(x, FRANJAS_NEGOCIO, 1000))
    d["veces_txt"] = d["veces"].map(lambda x: "pocos datos" if pd.isna(x) else f"{x:.1f} veces")
    d["ingreso_txt"] = d["ingreso_mes"].map(lambda x: "—" if pd.isna(x) else f"{x:,.0f} €/mes".replace(",", "."))
    d["alquiler_txt"] = d["alquiler_60m2"].map(lambda x: "—" if pd.isna(x) else f"{x:,.0f} €/mes".replace(",", "."))
    mapa = mapa_coloreado(d, ["barrio", "veces_txt", "ingreso_txt", "alquiler_txt"],
                          ["Barrio", "Turístico ÷ alquiler normal", "Turístico (bruto)", "Alquiler 60 m²"])
    f = B[(B["n_anuncios"] >= 20) & (B["n_viviendas"] >= MIN_VIVIENDAS)]
    top = f.nlargest(5, "veces_larga_estancia")
    total_anuncios = int(ANUNCIOS_VAC.shape[0])
    texto = (
        f"### 💸 ¿Por qué hay tantos pisos turísticos?\n"
        f"En la mitad de los barrios, un piso turístico ingresa al menos **{f['veces_larga_estancia'].median():.1f} veces** "
        "lo que un alquiler normal de 60 m² (en bruto, antes de limpieza, gestión, impuestos y noches vacías).\n\n"
        "**Donde más compensa:** " + ", ".join(
            f"{nombre_visible(r['barrio'])} ({r['veces_larga_estancia']:.1f}×)" for _, r in top.iterrows()) + ".\n\n"
        f"🏨 **{total_anuncios:,} pisos turísticos activos** en Airbnb frente a **{B['n_vut'].sum():,.0f} con licencia** "
        f"en el censo del Ayuntamiento: **{total_anuncios / B['n_vut'].sum():.1f} anuncios por cada licencia**. "
        "Alrededor de un 30 % de los anuncios no indica número de registro (no significa necesariamente que sean "
        "ilegales: puede ser un trámite en curso o un dato sin rellenar).\n\n".replace(",", ".")
        + "*Ingresos estimados por Inside Airbnb a partir de reseñas y precios: son una aproximación.*"
    )
    return leyenda(FRANJAS_NEGOCIO, "Pocos datos") + mapa, texto


# =====================================================================================
# ℹ️ CÓMO FUNCIONA
# =====================================================================================
COMO_FUNCIONA = f"""
## ℹ️ Cómo funciona

Un proyecto de ciencia de datos de principio a fin, hecho solo con **datos abiertos**.

### 🗂️ Datos
- **Precios de alquiler:** Sistema Estatal de Referencia del Precio del Alquiler de Vivienda (SERPAVI, Ministerio de Vivienda),
  contratos declarados a Hacienda, por sección censal ({ANO_BASE}–{ANO_ULTIMO}). Son contratos reales, no anuncios.
- **Lugares (45.000):** censo de locales y terrazas del Ayuntamiento de Madrid (datos.madrid.es, CC BY 4.0)
  combinado con © OpenStreetMap (ODbL). El censo aporta, por ejemplo, 6 veces más discotecas y bares de copas que OpenStreetMap.
- **Transporte:** horarios GTFS de Metro, Metro Ligero, Cercanías (CRTM / Renfe) y autobuses EMT.
- **Direcciones:** Nominatim (© OpenStreetMap).

### 🚇 Tiempos de viaje
**842.456 trayectos** calculados con r5py (el motor de rutas R5 de Conveyal) desde cada barrio a una rejilla de 500 m de toda la ciudad:
transporte público un martes a las 8:30 (con transbordos y esperas reales), bici, coche sin tráfico y andando.

### 🌿 Calidad de vida
- **Aire:** NO₂ medio de 2025 de las 23 estaciones del Ayuntamiento, interpolado a cada sección censal con IDW
  (las estaciones cercanas pesan más). Validado dejando cada estación fuera: error medio de ±3,7 µg/m³.
- **Verde:** % de superficie de parque y distancia hasta el borde del parque más cercano (y de uno de más de 10 ha).
- **Tráfico:** distancia a autopistas y avenidas principales, y % del barrio a menos de 100 m de una. Es una
  aproximación del ruido, no una medición.

### 🧳 Alquiler vacacional
- **Anuncios de Airbnb** de Inside Airbnb (17/09/2026, CC BY 4.0): solo pisos enteros, estancias de menos de 30 noches,
  activos (con reseñas en el último año) y con precio entre 15 y 2.000 €/noche. Quedan unos 9.200.
- Precio típico = mediana por barrio y número de personas (solo con al menos 5 anuncios; 10 para recomendar).
- El precio es el del anuncio el día de la descarga: cambia según la temporada.

### 🎯 Recomendador
Cada barrio tiene índices de 0 a 1 (por percentiles) de transporte, ocio, cultura, salud, familia, deporte, tranquilidad y comercio.
La puntuación pondera esos índices según lo que te importa, y filtra por presupuesto y tiempo máximo.
El **coste real** suma al alquiler las horas al año que pasarías en el transporte, valoradas al precio que elijas.

### 🤖 Modelo de precio (LightGBM + SHAP)
- Predice el €/m² de **2.345 secciones censales** con 37 variables: tiempo al centro en transporte público, accesibilidad,
  lugares a menos de 500 m, distancias al metro y a parques, tamaño medio de los pisos...
- **Validación espacial:** se entrena con 20 distritos y se predice el que falta. Error medio de **1,34 €/m² (9,8 %)**,
  **R² = 0,70**. Con una validación al azar habría salido R² = 0,87: demasiado optimista, porque las secciones vecinas se parecen.
- **SHAP** explica qué sube y qué baja el precio. Lo que más pesa es el **tiempo al centro en transporte público**:
  cuatro veces más que la distancia en línea recta.
- "Más barato de lo que debería" significa que cuesta menos de lo que su transporte y servicios harían esperar.
  El modelo no conoce la renta, el tipo de vivienda ni el estado de los edificios.

### ⚠️ Limitaciones
- Precios de contratos de {ANO_ULTIMO}; la estimación de 2026 es una extrapolación de la tendencia.
- Los tiempos se calculan desde el barrio, no desde cada portal. Solo Madrid capital.
- El precio por habitación es orientativo (piso entero ÷ habitaciones).
- OpenStreetMap y el censo pueden tener algún local desactualizado.

---
Hecho por **Pablo Zueco** · Código en [GitHub](https://github.com/pzueco/donde-vivir-madrid) ·
Python, GeoPandas, r5py, LightGBM, SHAP, Folium, Plotly y Gradio.
"""


# =====================================================================================
# INTERFAZ
# =====================================================================================
# A partir de Gradio 6, el tema y el CSS se pasan a launch() en vez de a Blocks()
GRADIO_6 = int(gr.__version__.split(".")[0]) >= 6
ESTILO = {"theme": TEMA, "css": CSS}

with gr.Blocks(title="¿Dónde vivir en Madrid?", **({} if GRADIO_6 else ESTILO)) as demo:
    gr.HTML(PORTADA)

    # ------------------------------------------------------------------ ¿Qué buscas?
    gr.HTML('<div class="titulo-seccion" style="margin-top:22px">¿Qué buscas?</div>')
    modo_app = gr.Radio([MODO_LARGA, MODO_VAC], value=MODO_LARGA, show_label=False, elem_id="que-buscas")

    # ================================================================== 🏠 VIVIR (larga estancia)
    with gr.Column(visible=True) as col_larga:
        # ------------------------------------------------------------------ 👤 Tus datos
        with gr.Column(elem_classes="tarjeta", elem_id="tus-datos"):
            gr.HTML('<div class="titulo-seccion">👤 Tus datos · ¿para quién buscas?</div>')
            para_quien = gr.Radio(list(PARA_QUIEN), value="🙋  Para mí", show_label=False, elem_id="para-quien")
            with gr.Row():
                habitaciones = gr.Radio(["Estudio", "1"], value="1", label="Habitaciones")
                m2 = gr.Slider(25, 150, value=50, step=5, label="Metros cuadrados del piso")
                presupuesto = gr.Slider(300, 3000, value=1000, step=25, label="Presupuesto para el piso (€/mes)")
            with gr.Row():
                trabajo = gr.Dropdown(list(ZONAS_TRABAJO), value="Nuevos Ministerios / AZCA",
                                      label="¿Dónde trabajas o estudias?")
                direccion = gr.Textbox(label=TEXTO_DIRECCION, placeholder=EJEMPLO_DIRECCION)
                sueldo = gr.Number(value=1600, label="Sueldo neto mensual (€) · opcional")
            usar_2026 = gr.Checkbox(value=False, label=TEXTO_2026)

        with gr.Tabs(elem_id="pestanas"):
            # ------------------------------------------------------------------ 🔍 Encuentra tu barrio
            with gr.Tab("🔍 Encuentra tu barrio") as tab_encontrar:
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1, elem_classes="tarjeta"):
                        gr.Markdown("### ❤️ Lo que te importa")
                        perfil = gr.Dropdown(list(PERFILES), value="joven", label="Perfil")
                        with gr.Accordion("Ajustar a mano (0 = nada, 3 = mucho)", open=False):
                            sliders = [
                                gr.Slider(0, 3, value=PERFILES["joven"].get(k, 0), step=1,
                                          label=ETIQUETAS[k].capitalize())
                                for k in INDICES
                            ]
                        max_minutos = gr.Slider(15, 90, value=45, step=5, label="Tiempo máximo hasta el trabajo (min)")
                        with gr.Accordion("⏳ ¿Cuánto vale tu tiempo?", open=False):
                            valor_hora = gr.Slider(0, 30, value=10, step=1, label="Valor de una hora de transporte (€)")
                        boton = gr.Button("🔍 Buscar mi barrio", variant="primary", elem_classes="boton-principal")
                    with gr.Column(scale=2):
                        vista = gr.Radio([VISTA_RECOMENDADOS, VISTA_TIEMPOS], value=VISTA_RECOMENDADOS, show_label=False)
                        modo = gr.Radio(list(MODOS), value="🚇 Transporte público", label="¿Cómo te mueves?", visible=False)
                        mapa = gr.HTML()
                        resumen = gr.Markdown(elem_classes="resumen")
                tabla = gr.Dataframe(interactive=False, datatype="markdown")

            # ------------------------------------------------------------------ 🏘️ Ficha de barrio
            with gr.Tab("🏘️ Ficha de barrio") as tab_ficha:
                with gr.Row(elem_classes="tarjeta"):
                    barrio_ficha = gr.Dropdown(list(NOMBRE_A_BARRIO), value="Universidad (Malasaña)", label="Barrio", scale=2)
                    otro_ficha = gr.Dropdown([NINGUNO] + list(NOMBRE_A_BARRIO), value=NINGUNO,
                                             label="Comparar con… (opcional)", scale=2)
                    boton_ficha = gr.Button("Ver ficha", variant="primary", elem_classes="boton-principal", scale=1)
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1):
                        ficha_a = gr.Markdown(elem_classes="resumen")
                    ficha_b = gr.Markdown(elem_classes="resumen", visible=False)
                    with gr.Column(scale=1):
                        mapa_f = gr.HTML()
                with gr.Row():
                    radar_f = gr.Plot()
                    evolucion_f = gr.Plot()

            # ------------------------------------------------------------------ 🏡 Un piso concreto
            with gr.Tab("🏡 Un piso concreto") as tab_piso:
                with gr.Column(elem_classes="tarjeta"):
                    gr.Markdown("### ¿Has visto un piso? Comprueba si el precio es normal y qué tiene alrededor",
                                elem_classes="intro")
                    with gr.Row():
                        direccion_piso = gr.Textbox(label="Dirección del piso", value="Calle de Fuencarral 100",
                                                    placeholder="Ej.: Calle de Bravo Murillo 150", scale=3)
                        precio_piso = gr.Number(value=1200, label="Precio del anuncio (€/mes) · opcional", scale=1)
                        m2_piso = gr.Number(value=60, label="Metros cuadrados", scale=1)
                    with gr.Row():
                        radio_piso = gr.Slider(300, 2000, value=1000, step=100, label="¿Hasta qué distancia? (metros)")
                    with gr.Accordion("¿Qué te interesa tener cerca?", open=False):
                        tipos_piso = gr.CheckboxGroup(list(TIPOS_LUGAR), value=TIPOS_POR_DEFECTO, show_label=False)
                    boton_piso = gr.Button("🔎 Analizar el piso", variant="primary", elem_classes="boton-principal")
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1):
                        texto_piso = gr.Markdown(elem_classes="resumen")
                        resumen_piso = gr.Markdown(elem_classes="resumen")
                    with gr.Column(scale=2):
                        mapa_piso = gr.HTML()
                tabla_piso = gr.Dataframe(interactive=False, datatype="markdown")

            # ------------------------------------------------------------------ 📊 Madrid en datos
            with gr.Tab("📊 Madrid en datos") as tab_datos:
                with gr.Tabs():
                    with gr.Tab("🤖 ¿Caro o barato para lo que ofrece?") as tab_modelo:
                        gr.Markdown(
                            "Un modelo de machine learning (LightGBM) calcula cuánto **debería** costar cada barrio "
                            "según su transporte, servicios y ocio, y lo compara con lo que se paga de verdad. "
                            "Validado prediciendo cada distrito sin haberlo visto: error medio del 9,8 %.",
                            elem_classes="intro",
                        )
                        mapa_modelo_html = gr.HTML()
                        with gr.Row():
                            with gr.Column():
                                gr.Markdown("### 🟢 Más baratos de lo que deberían")
                                baratos_modelo = gr.Dataframe(interactive=False)
                            with gr.Column():
                                gr.Markdown("### 🔴 Más caros de lo que deberían")
                                caros_modelo = gr.Dataframe(interactive=False)

                    with gr.Tab("🧩 Tipos de barrio") as tab_tipos:
                        with gr.Row(equal_height=False):
                            with gr.Column(scale=1):
                                texto_tipos = gr.Markdown(elem_classes="resumen")
                            with gr.Column(scale=2):
                                mapa_tipos_html = gr.HTML()

                    with gr.Tab("🌿 Calidad de vida") as tab_calidad:
                        capa_calidad = gr.Radio(list(CAPAS_CALIDAD), value="🌿 Calidad de vida (todo)", show_label=False)
                        with gr.Row(equal_height=False):
                            with gr.Column(scale=1):
                                texto_calidad = gr.Markdown(elem_classes="resumen")
                            with gr.Column(scale=2):
                                mapa_calidad_html = gr.HTML()

                    with gr.Tab("🏨 Pisos turísticos") as tab_turismo:
                        gr.Markdown("Pisos turísticos por cada 100 pisos de alquiler residencial.", elem_classes="intro")
                        with gr.Row(equal_height=False):
                            with gr.Column(scale=1):
                                texto_turismo = gr.Markdown(elem_classes="resumen")
                            with gr.Column(scale=2):
                                mapa_turismo_html = gr.HTML()

                    with gr.Tab("💰 ¿Dónde me lo puedo permitir?") as tab_aseq:
                        gr.Markdown("Usa tu sueldo, los metros y para quién buscas de *Tus datos*.", elem_classes="intro")
                        with gr.Row():
                            porcentaje = gr.Slider(20, 50, value=30, step=1, label="% máximo del sueldo para el alquiler", scale=3)
                            boton_aseq = gr.Button("Calcular", variant="primary", elem_classes="boton-principal", scale=1)
                        resumen_aseq = gr.Markdown(elem_classes="resumen")
                        mapa_aseq = gr.HTML()

                    with gr.Tab("📈 Evolución del alquiler") as tab_evo:
                        barrios_evo = gr.Dropdown(
                            list(NOMBRE_A_BARRIO),
                            value=["Universidad (Malasaña)", "Embajadores (Lavapiés)", "Vista Alegre"],
                            multiselect=True, max_choices=5, label="Barrios a comparar (hasta 5)",
                        )
                        grafico_evo = gr.Plot()
                        resumen_evo = gr.Markdown(elem_classes="resumen")
                        gr.Markdown(f"### 🔥 Los 10 barrios donde más ha subido el alquiler ({ANO_BASE}–{ANO_ULTIMO})")
                        ranking_evo = gr.Dataframe(interactive=False)

            # ------------------------------------------------------------------ ℹ️ Cómo funciona
            with gr.Tab("ℹ️ Cómo funciona"):
                gr.Markdown(COMO_FUNCIONA)


    # ================================================================== 🧳 UNOS DÍAS (vacacional)
    with gr.Column(visible=False) as col_vac:
        with gr.Column(elem_classes="tarjeta", elem_id="tus-datos-vac"):
            gr.HTML('<div class="titulo-seccion">🧳 Tu viaje</div>')
            with gr.Row():
                grupo_vac = gr.Radio(list(GRUPOS_VAC), value="👤 1-2 personas", label="¿Cuántos sois?")
                presupuesto_vac = gr.Slider(50, 500, value=180, step=10, label="Presupuesto por noche (€)")
                plan_vac = gr.Radio(list(PLANES_VAC), value="🏛️ Turismo y cultura", label="¿Qué plan?")
        with gr.Tabs():
            with gr.Tab("🗺️ Dónde alojarte") as tab_vac_donde:
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1):
                        resumen_vac = gr.Markdown(elem_classes="resumen")
                    with gr.Column(scale=2):
                        mapa_vac = gr.HTML()
                tabla_vac = gr.Dataframe(interactive=False)
            with gr.Tab("🏘️ Ficha vacacional") as tab_vac_ficha:
                with gr.Row(elem_classes="tarjeta"):
                    barrio_vac = gr.Dropdown(list(NOMBRE_A_BARRIO), value="Cortes (Huertas)", label="Barrio")
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1):
                        ficha_vac_md = gr.Markdown(elem_classes="resumen")
                    with gr.Column(scale=1):
                        mapa_ficha_vac = gr.HTML()
            with gr.Tab("📍 Precio cerca de un sitio") as tab_vac_sitio:
                with gr.Row(elem_classes="tarjeta"):
                    direccion_vac = gr.Textbox(value="Museo del Prado", label="Dirección o sitio que quieres tener cerca",
                                               placeholder="Ej.: Plaza Mayor, Estadio Santiago Bernabéu…", scale=3)
                    radio_vac = gr.Slider(200, 1500, value=600, step=100, label="Distancia (m)", scale=1)
                    boton_vac = gr.Button("🔎 Ver precios", variant="primary", elem_classes="boton-principal", scale=1)
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1):
                        texto_sitio_vac = gr.Markdown(elem_classes="resumen")
                    with gr.Column(scale=2):
                        mapa_sitio_vac = gr.HTML()
            with gr.Tab("💸 El negocio turístico") as tab_vac_negocio:
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1):
                        texto_negocio = gr.Markdown(elem_classes="resumen")
                    with gr.Column(scale=2):
                        mapa_negocio = gr.HTML()

    gr.Markdown(
        "*Datos abiertos: SERPAVI (Ministerio de Vivienda), Ayuntamiento de Madrid, CRTM, EMT y © OpenStreetMap. "
        "Más detalles en la pestaña ℹ️ Cómo funciona.*",
        elem_classes="pie",
    )

    # ================================================================== eventos
    datos_piso = [para_quien, habitaciones, presupuesto, m2, trabajo, direccion, usar_2026]

    # 👤 Tus datos
    para_quien.change(cambiar_para_quien, para_quien, [habitaciones, presupuesto, perfil] + sliders)
    habitaciones.change(m2_de_habitaciones, habitaciones, m2)
    perfil.change(pesos_de_perfil, perfil, sliders)

    # 🔍 Encuentra tu barrio
    entradas_encontrar = [vista, modo] + datos_piso + [max_minutos, valor_hora] + sliders
    salidas_encontrar = [mapa, tabla, resumen]
    vista.change(cambiar_vista, vista, modo)
    for disparador in [boton.click, vista.change, modo.change, direccion.submit]:
        disparador(encontrar, entradas_encontrar, salidas_encontrar)

    # 🏘️ Ficha de barrio (solo se calcula al entrar en la pestaña o al pedirla)
    entradas_ficha = [barrio_ficha, otro_ficha, para_quien, habitaciones, m2, trabajo, direccion, usar_2026, sueldo]
    salidas_ficha = [ficha_a, ficha_b, mapa_f, radar_f, evolucion_f]
    for disparador in [tab_ficha.select, boton_ficha.click, barrio_ficha.change, otro_ficha.change]:
        disparador(ficha, entradas_ficha, salidas_ficha)

    # 🏡 Un piso concreto
    entradas_piso = [direccion_piso, precio_piso, m2_piso, radio_piso, tipos_piso, trabajo, direccion, usar_2026]
    salidas_piso = [mapa_piso, texto_piso, resumen_piso, tabla_piso]
    for disparador in [tab_piso.select, boton_piso.click, direccion_piso.submit]:
        disparador(piso, entradas_piso, salidas_piso)

    # 📊 Madrid en datos
    salidas_modelo = [mapa_modelo_html, baratos_modelo, caros_modelo]
    tab_datos.select(mapa_modelo, None, salidas_modelo)
    tab_modelo.select(mapa_modelo, None, salidas_modelo)
    tab_tipos.select(mapa_tipos, None, [mapa_tipos_html, texto_tipos])
    tab_turismo.select(mapa_turismo, None, [mapa_turismo_html, texto_turismo])
    for disparador in [tab_calidad.select, capa_calidad.change]:
        disparador(mapa_calidad, capa_calidad, [mapa_calidad_html, texto_calidad])
    entradas_aseq = [sueldo, porcentaje, para_quien, habitaciones, m2, usar_2026]
    for disparador in [tab_aseq.select, boton_aseq.click, porcentaje.release]:
        disparador(calcular_asequibilidad, entradas_aseq, [mapa_aseq, resumen_aseq])
    for disparador in [tab_evo.select, barrios_evo.change]:
        disparador(ver_evolucion, barrios_evo, [grafico_evo, resumen_evo, ranking_evo])

    # 🧳 Modo vacacional
    modo_app.change(cambiar_modo, modo_app, [col_larga, col_vac])
    entradas_donde = [grupo_vac, presupuesto_vac, plan_vac]
    salidas_donde = [mapa_vac, tabla_vac, resumen_vac]
    for disparador in [modo_app.change, tab_vac_donde.select, grupo_vac.change, presupuesto_vac.release, plan_vac.change]:
        disparador(donde_alojarte, entradas_donde, salidas_donde)
    for disparador in [tab_vac_ficha.select, barrio_vac.change, grupo_vac.change]:
        disparador(ficha_vacacional, [barrio_vac, grupo_vac], [ficha_vac_md, mapa_ficha_vac])
    for disparador in [tab_vac_sitio.select, boton_vac.click, direccion_vac.submit]:
        disparador(precio_direccion, [direccion_vac, grupo_vac, radio_vac], [mapa_sitio_vac, texto_sitio_vac])
    tab_vac_negocio.select(negocio_turistico, None, [mapa_negocio, texto_negocio])

    # Al abrir la app solo se calcula la primera pestaña
    demo.load(encontrar, entradas_encontrar, salidas_encontrar)


if __name__ == "__main__":
    demo.launch(**(ESTILO if GRADIO_6 else {}))
