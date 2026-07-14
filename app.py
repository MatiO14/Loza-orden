import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import date, datetime, timedelta
from streamlit_calendar import calendar

# --- CONFIGURACIÓN DE INTERFAZ ---
st.set_page_config(page_title="Turnos Loza Opazo", page_icon="🍽️", layout="centered")

START_DATE = date(2026, 7, 13)
ORDEN = ['Máximo', 'Matias', 'Ignacio', 'Marianela', 'Andrés']

# Paleta de colores para el calendario
COLORES = {
    'Máximo': '#1f77b4',   # Azul
    'Matias': '#ff7f0e',   # Naranja
    'Ignacio': '#2ca02c',  # Verde
    'Marianela': '#9467bd',# Morado
    'Andrés': '#d62728'    # Rojo
}

def obtener_turno_original(fecha_objetivo):
    diferencia_dias = (fecha_objetivo - START_DATE).days
    return ORDEN[diferencia_dias % 5]

# --- CONEXIÓN A GOOGLE SHEETS ---
@st.cache_resource
def conectar_sheets():
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    credenciales = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"],
        scopes=scopes
    )
    cliente = gspread.authorize(credenciales)
    return cliente.open_by_url(st.secrets["sheet_url"]).sheet1

try:
    hoja_cambios = conectar_sheets()
    df_cambios = pd.DataFrame(hoja_cambios.get_all_records())
except Exception as e:
    st.error("⚠️ Error de conexión con Google Sheets.")
    df_cambios = pd.DataFrame()

# --- PREPARAR DATOS DEL CALENDARIO ---
hoy = date.today()
# Cargamos desde 5 días atrás hasta 35 días en el futuro para llenar la vista mensual
fechas_calendario = [hoy - timedelta(days=5) + timedelta(days=i) for i in range(40)]

eventos = []
opciones_fechas = [] 

for f in fechas_calendario:
    fecha_str = f.strftime("%Y-%m-%d")
    turno_final = obtener_turno_original(f)
    titulo_evento = turno_final
    
    # Revisar si hay intercambios en la base de datos
    if not df_cambios.empty and 'Fecha' in df_cambios.columns:
        filtro = df_cambios[df_cambios['Fecha'] == fecha_str]
        if not filtro.empty:
            ultimo_cambio = filtro.iloc[-1]
            turno_final = ultimo_cambio['Recibe']
            titulo_evento = f"🔄 {turno_final}" # Le pone un ícono si fue un trueque

    # Asignar el color correspondiente a la persona
    color_evento = COLORES.get(turno_final, '#808080')

    # Crear el bloque del calendario
    eventos.append({
        "title": titulo_evento,
        "start": fecha_str,
        "end": fecha_str,
        "color": color_evento,
    })
    
    # Solo mostrar en el formulario de cambios los días de hoy en adelante
    if f >= hoy:
        opciones_fechas.append(f"{fecha_str} - Turno de: {turno_final}")

# --- INTERFAZ VISUAL ---
st.title("🍽️ Calendario de Turnos")

# 1. ESTADO DE HOY (Destacado arriba)
turno_hoy = obtener_turno_original(hoy)
if not df_cambios.empty and 'Fecha' in df_cambios.columns:
    filtro_hoy = df_cambios[df_cambios['Fecha'] == hoy.strftime("%Y-%m-%d")]
    if not filtro_hoy.empty:
        turno_hoy = filtro_hoy.iloc[-1]['Recibe']

st.success(f"### 📅 Hoy le toca lavar a: **{turno_hoy}**")

st.write("---")

# 2. EL CALENDARIO INTERACTIVO
opciones_calendario = {
    "headerToolbar": {
        "left": "prev,next today",
        "center": "title",
        "right": "dayGridMonth"
    },
    "initialView": "dayGridMonth",
    "locale": "es", # Todo en español
    "contentHeight": "auto"
}

calendar(events=eventos, options=opciones_calendario)

st.write("---")

# 3. PANEL DE INTERCAMBIOS
st.header("🔄 Registrar Intercambio")
with st.form("form_cambio"):
    fecha_seleccionada = st.selectbox("1. Selecciona el día a cambiar:", opciones_fechas)
    
    col1, col2 = st.columns(2)
    with col1:
        quien_entrega = st.selectbox("2. ¿Quién entrega el turno?", ORDEN)
    with col2:
        quien_recibe = st.selectbox("3. ¿Quién asume el turno?", ORDEN)
        
    enviado = st.form_submit_button("Guardar Intercambio", type="primary")
    
    if enviado:
        if quien_entrega == quien_recibe:
            st.warning("⚠️ La persona que entrega y la que recibe no pueden ser la misma.")
        else:
            fecha_limpia = fecha_seleccionada.split(" ")[0]
            marca_tiempo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                hoja_cambios.append_row([fecha_limpia, quien_entrega, quien_recibe, marca_tiempo])
                st.success(f"✅ ¡Cambio guardado! {quien_recibe} lavará el {fecha_limpia}.")
                st.rerun() # Actualiza el calendario instantáneamente
            except Exception:
                st.error("Hubo un error al guardar en la base de datos.")
