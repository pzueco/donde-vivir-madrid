# 🏠 ¿Dónde vivir en Madrid?

**Encuentra tu barrio en Madrid según tu presupuesto, dónde trabajas y lo que te importa.** Con tiempos reales en transporte público, precios oficiales de alquiler y modelos de machine learning que te dicen qué barrios están baratos para lo que ofrecen. Hecho de principio a fin con **datos abiertos**.

👉 **[Prueba la app en Hugging Face](https://huggingface.co/spaces/pablozueco/donde-vivir-madrid)**

![Portada de la app](docs/captura_portada.png)

---

## ✨ Qué puedes hacer

La app tiene dos modos:

### 🏠 Vivir (alquiler de larga estancia)
Indicas una sola vez para quién buscas (para ti, en pareja o familia, o una habitación en piso compartido), tu presupuesto, dónde trabajas y tu sueldo. Después:

| Pestaña | Qué hace |
| --- | --- |
| 🔍 **Encuentra tu barrio** | Los barrios que mejor encajan contigo según lo que te importa (transporte, ocio, tranquilidad, aire limpio, familia...), con su alquiler, los minutos hasta tu trabajo y su **coste real** (alquiler + el tiempo que pasas en el transporte). También el mapa de cuánto se tarda desde cada barrio en transporte, bici, coche o andando. |
| 🏘️ **Ficha de barrio** | Todo de un barrio en una pantalla: precio y rango habitual, si está caro o barato **según el modelo** y por qué, tiempos a tu trabajo con enlace a Google Maps, calidad de vida, pisos turísticos, **barrios parecidos** (y si son más baratos), qué tiene cerca y la evolución del alquiler. Permite comparar dos barrios. |
| 🏡 **Un piso concreto** | Escribes la dirección y el precio de un anuncio: te dice si te están cobrando de más, cuánto tardas al trabajo y qué tienes alrededor (bares, terrazas, parques, metro, supermercados...). |
| 📊 **Madrid en datos** | Mapas del modelo de precio, tipos de barrio, calidad de vida, pisos turísticos, asequibilidad según tu sueldo y evolución del alquiler. |

![Ficha de barrio](docs/captura_ficha.png)

### 🧳 Unos días (alquiler vacacional)
Precio por noche de cada barrio según cuántos sois, los mejores barrios para tu presupuesto y tu plan (cultura, ocio o tranquilidad), el precio típico **cerca de un sitio concreto** (por ejemplo, el Museo del Prado) y cuánto más ingresa un piso turístico frente a uno de alquiler normal.

![Modo vacacional](docs/captura_vacacional.png)

---

## 🔎 Algunos hallazgos

**Transporte**
- **Lo que marca el alquiler es lo bien conectado que estés, no lo cerca que estés.** En el modelo de precio, el tiempo hasta el centro en transporte público pesa más de 4 veces que la distancia en línea recta.
- Desde Nuevos Ministerios hay **9 barrios a menos de 15 minutos, 68 a menos de 30 y 124 a menos de 45**. Atocha está a casi 4 km, pero a menos de 15 minutos gracias al Cercanías.
- **¿Cuánto vale tu tiempo?** Vivir en Moscardó cuesta 271 €/mes menos que en Cuatro Caminos, pero supone 139 horas más al año en transporte. Cuatro Caminos solo compensa si tu hora vale más de unos 23 €.

**Precio**
- El transporte, los servicios y el ocio explican **el 70 % de las diferencias de precio** entre zonas de Madrid.
- A igualdad de transporte, **vivir rodeado de restaurantes encarece el alquiler, pero vivir rodeado de bares lo abarata**.
- **Moscardó** ofrece lo mismo que Hispanoamérica o Nueva España, que cuestan entre un 34 y un 56 % más. Pero también está entre los barrios con peor calidad de vida, por la A-42 y Plaza Elíptica: dos análisis distintos que encajan.
- **En Madrid se paga por estar en el centro, no por respirar mejor:** la calidad de vida (aire, verde, tráfico) tiene una relación negativa con el precio (−0,22).

**Turismo**
- **La mitad de los pisos turísticos con licencia está en solo 5 barrios de 131**, todos en el distrito Centro. En Sol hay 42 por cada 100 pisos de alquiler residencial.
- Hay **1,7 anuncios activos en Airbnb por cada licencia** del censo, y el 30 % de los anuncios no indica número de registro.
- En la mitad de los barrios, **un piso turístico ingresa al menos 2,1 veces lo que uno de alquiler normal** (en bruto). En Los Jerónimos, 3,8 veces.
- Los pisos turísticos se concentran donde el alquiler ya era caro (correlación de +0,61 con el precio), pero **a nivel de barrio no se ve que donde hay más haya subido más el alquiler** entre 2019 y 2024: lo que más ha subido es el sur.

**Datos**
- OpenStreetMap solo tenía **1 de cada 6 discotecas y bares de copas** del censo oficial de locales. El 40 % de los bares de Madrid tiene terraza.

<table>
  <tr>
    <td><img src="docs/mapa_tiempos_nm.png" alt="Tiempos hasta Nuevos Ministerios"></td>
    <td><img src="docs/mapa_modelo.png" alt="Modelo de precio"></td>
  </tr>
  <tr>
    <td><img src="docs/mapa_calidad_vida.png" alt="Calidad de vida"></td>
    <td><img src="docs/mapa_pisos_turisticos.png" alt="Pisos turísticos"></td>
  </tr>
</table>

---

## 🤖 Machine learning

### Modelo de precio: ¿caro o barato para lo que ofrece?
Un **LightGBM** predice el €/m² del alquiler de **2.345 secciones censales** a partir de 37 variables: tiempo al centro en transporte público, número de sitios alcanzables en 30 minutos, lugares a menos de 500 m (bares, restaurantes, supermercados, gimnasios, parques...), distancias al metro y a los parques y tamaño medio de los pisos. No usa el distrito, el barrio ni las coordenadas, para que explique el precio por lo que tiene cada zona y no lo memorice.

**Validación espacial:** se entrena con 20 distritos y se predice el que falta. Si se mezclan secciones al azar, el modelo "hace trampa", porque cada sección se parece mucho a su vecina.

| Modelo | Error medio (€/m²) | Error medio | R² |
| --- | --- | --- | --- |
| Media de Madrid (referencia) | 2,64 | 19,3 % | −0,08 |
| Regresión lineal (Ridge) | 1,52 | 11,1 % | 0,55 |
| **LightGBM** | **1,34** | **9,8 %** | **0,70** |
| LightGBM con validación al azar (demasiado optimista) | 0,83 | 6,0 % | 0,87 |

Con **SHAP** se explica qué sube y qué baja el precio de cada zona. La diferencia entre el precio real y el que predice el modelo dice qué barrios son **más baratos de lo que deberían** (Santa Eugenia −19 %, Valdebernardo, San Cristóbal, Moscardó, Pacífico...) y cuáles **más caros** (Ciudad Jardín +27 %, Valdemarín, Aravaca, Recoletos: zonas de chalets o de prestigio, algo que el modelo no mide).

<p align="center"><img src="docs/shap_resumen.png" width="650" alt="SHAP"></p>

### Barrios gemelos: tipos de barrio y barrios parecidos
- **K-Means** agrupa los 131 barrios en **4 tipos** según lo que ofrecen (sin usar el precio): centro con ambiente, barrio completo, residencial de barrio y periferia tranquila. Aun así, los tipos salen ordenados por precio, lo que confirma que tienen sentido. La silueta es baja (0,26): los barrios de Madrid no forman grupos cerrados, sino un continuo.
- **Vecinos más cercanos** busca los 5 barrios más parecidos a cada uno. Por ejemplo, el gemelo de Malasaña es Lavapiés (92 % parecido, 6 % más barato).

<p align="center"><img src="docs/mapa_tipos_barrio.png" width="480" alt="Tipos de barrio"></p>

### Calidad del aire interpolada
El NO₂ medio de 2025 de las 23 estaciones del Ayuntamiento se interpola a cada sección censal con **IDW** (distancia inversa ponderada). Se valida dejando cada estación fuera: error medio de **±3,7 µg/m³**. Es mayor que las diferencias entre barrios vecinos, así que la app solo da por buenos los contrastes grandes, y lo dice.

---

## 🗂️ Datos

| Fuente | Qué aporta | Licencia |
| --- | --- | --- |
| [SERPAVI – Ministerio de Vivienda](https://www.mivau.gob.es/vivienda/alquila-bien-es-tu-derecho/serpavi) | Precio del alquiler (€/m², percentiles) por sección censal, contratos declarados a Hacienda (2011–2024) | Datos públicos |
| [Ayuntamiento de Madrid – datos.madrid.es](https://datos.madrid.es) | Barrios y secciones censales, censo de locales y terrazas, calidad del aire, estaciones, GTFS de la EMT | CC BY 4.0 |
| [CRTM](https://datos.crtm.es) y Renfe | Horarios GTFS de Metro, Metro Ligero y Cercanías | Datos abiertos |
| [OpenStreetMap](https://www.openstreetmap.org) | Lugares de interés, parques, grandes vías y red de calles (vía `osmnx` y [Geofabrik](https://download.geofabrik.de/europe/spain.html)) | ODbL |
| [Inside Airbnb](https://insideairbnb.com/get-the-data/) | Anuncios de Airbnb en Madrid (17/09/2026) | CC BY 4.0 |
| [Nominatim](https://nominatim.org) | Búsqueda de direcciones | © OpenStreetMap |

Foto de la portada: Gran Vía y Edificio Metrópolis, de Guzmán Lozano ([CC BY 2.0](https://creativecommons.org/licenses/by/2.0/), Wikimedia Commons).

---

## ⚙️ Cómo está hecho

Cada notebook es un paso del proyecto y guarda sus resultados en `data/processed/`. La app solo lee los archivos ya calculados de `app/data/`.

| Notebook | Qué hace |
| --- | --- |
| `01_barrios` | Límites de distritos, barrios y secciones censales |
| `02_precios_alquiler` | Precios del SERPAVI cruzados con las secciones (97,8 % de cruce) |
| `03_ocio_servicios` | Lugares de interés de OpenStreetMap (~28 categorías, configuradas en `config/poi_categories.yaml`) |
| `04_recomendador` | Índices de 0 a 1 por barrio (por percentiles) y perfiles |
| `05_tiempos_viaje` | **r5py**: 842.456 trayectos en transporte público desde 632 orígenes a una rejilla de 500 m (martes 8:30) |
| `06_itinerarios` | Tiempos en bici, coche (sin tráfico) y andando |
| `07_calidad_vida` | Aire (IDW validado), parques con su forma completa y cercanía a grandes vías |
| `08_economia` | Asequibilidad, rango de precios y evolución del alquiler con estimación de 2026 |
| `09_censo_locales` | Censo de locales del Ayuntamiento combinado con OpenStreetMap |
| `10_modelo_precio` | LightGBM + SHAP con validación espacial por distritos |
| `11_barrios_gemelos` | K-Means y vecinos más cercanos |
| `12_turistificacion` | Pisos turísticos con licencia por barrio |
| `13_alquiler_vacacional` | Anuncios de Airbnb: precio por noche, ocupación e ingresos |

`scripts/preparar_lugares.py` junta todos los lugares de interés para la app.

### 🧹 Calidad del dato: decisiones que importan
- **Coordenadas del censo de locales:** comprobadas cruzándolas con el barrio que dice el propio censo (99,97 % de acierto). Se descartó que estuvieran en el sistema antiguo ED50.
- **Pisos turísticos sin coordenadas:** el 86 % no tenía ubicación propia (son viviendas dentro de edificios). En vez de descartarlos, se asignaron por el barrio que indica el censo.
- **Dos fuentes de lugares:** las farmacias, muy reguladas, casi coinciden en el censo y en OpenStreetMap, lo que valida el cruce. Para el resto se usa el censo y se añade lo que solo está en OpenStreetMap (sin duplicar a menos de 50 m).
- **Anuncios de Airbnb:** solo pisos enteros, estancias de menos de 30 noches, activos en el último año y con precio razonable (de 23.109 a 9.177).
- **Precios poco fiables:** los barrios con menos de 300 viviendas alquiladas y las secciones con menos de 20 se excluyen de rankings y modelos.

### ⚠️ Limitaciones
- Los precios de alquiler son de contratos de 2024; la estimación de 2026 prolonga la tendencia de cada barrio.
- Los tiempos se calculan desde cada barrio, no desde cada portal, y solo dentro de Madrid capital.
- El precio por habitación en piso compartido es orientativo (piso entero ÷ habitaciones).
- El ruido se aproxima por la cercanía a grandes vías; no es una medición.
- El censo solo incluye pisos turísticos con licencia, y los precios por noche son los del anuncio el día de la descarga.

---

## 💻 Ejecutarlo en local

```bash
conda env create -f environment.yml
conda activate madrid
pip install geopy mapclassify

cd app
python app.py
```

Para regenerar los datos, ejecuta los notebooks en orden (`01` → `13`) y después `python scripts/preparar_lugares.py`. El cálculo de tiempos con r5py (notebook `05`) tarda algo más de una hora.

**Stack:** Python · pandas · GeoPandas · DuckDB · osmnx · r5py · scikit-learn · LightGBM · SHAP · Folium · Plotly · Gradio · Hugging Face Spaces

---

Hecho por **Pablo Zueco** · [GitHub](https://github.com/pzueco)
