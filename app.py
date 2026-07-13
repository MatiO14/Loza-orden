import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import date, datetime, timedelta

# --- CONFIGURACIÓN DE INTERFAZ ---
st.set_page_config(page_title="Turnos Loza Opazo", page_icon="🍽️", layout="centered")

# --- LÓGICA DE TURNOS ---
START_DATE = date(2026, 7, 13)
ORDEN = ['Máximo', 'Matias', 'Ignacio', 'Marianela', 'Andrés']
DIAS_SEMANA = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']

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
    # Conecta al documento usando la URL secreta
    return cliente.open_by_url(st.secrets["sheet_url"]).sheet1

# Intento de conexión
try:
    hoja_cambios = conectar_sheets()
    datos_cambios = hoja_cambios.get_all_records()
    df_cambios = pd.DataFrame(datos_cambios)
except Exception as e:
    st.error("⚠️ Error de conexión con Google Sheets. Revisa los secretos.")
    df_cambios = pd.DataFrame()

# --- PROCESAMIENTO DE DATOS ---
hoy = date.today()

# Generar los próximos 7 días
fechas_proximas = [hoy + timedelta(days=i) for i in range(7)]
calendario = []

for f in fechas_proximas:
    fecha_str = f.strftime("%Y-%m-%d")
    dia_nombre = DIAS_SEMANA[f.weekday()]
    turno_original = obtener_turno_original(f)
    turno_final = turno_original
    nota_cambio = ""

    # Revisar si hay un cambio registrado para esta fecha en el Google Sheet
    if not df_cambios.empty and 'Fecha' in df_cambios.columns:
        filtro = df_cambios[df_cambios['Fecha'] == fecha_str]
        if not filtro.empty:
            # Tomar el último cambio registrado para ese día
            ultimo_cambio = filtro.iloc[-1]
            turno_final = ultimo_cambio['Recibe']
            nota_cambio = f"🔄 Cambió con {ultimo_cambio['Entrega']}"

    calendario.append({
        "Fecha": f"{dia_nombre} {f.day}/{f.month}",
        "Fecha_ISO": fecha_str,
        "Responsable": turno_final,
        "Detalle": nota_cambio
    })

df_calendario = pd.DataFrame(calendario)

# --- INTERFAZ VISUAL ---
st.title("🍽️ Sistema de Turnos - Loza")

# 1. ESTADO DE HOY
responsable_hoy = df_calendario.iloc[0]['Responsable']
st.header("📅 ¿A quién le toca hoy?")
st.success(f"### Le toca a: **{responsable_hoy}**")

# 2. PRÓXIMOS DÍAS
st.header("📋 Próximos 7 días")
# Mostramos la tabla limpia sin la columna técnica Fecha_ISO
st.dataframe(df_calendario[['Fecha', 'Responsable', 'Detalle']], use_container_width=True, hide_index=True)

# 3. PANEL DE INTERCAMBIO
st.header("🔄 Registrar un Intercambio")
with st.form("form_cambio"):
    st.write("Si necesitas cambiar de día, regístralo aquí:")
    
    # Crear lista de fechas para el dropdown
    opciones_fechas = [f"{row['Fecha_ISO']} ({row['Fecha']})" for _, row in df_calendario.iterrows()]
    fecha_seleccionada = st.selectbox("Día a cambiar:", opciones_fechas)
    
    col1, col2 = st.columns(2)
    with col1:
        quien_entrega = st.selectbox("¿Quién entrega su turno?", ORDEN)
    with col2:
        quien_recibe = st.selectbox("¿Quién asume el turno?", ORDEN)
        
    enviado = st.form_submit_button("Guardar Intercambio", type="primary")
    
    if enviado:
        if quien_entrega == quien_recibe:
            st.warning("⚠️ La persona que entrega y la que recibe no pueden ser la misma.")
        else:
            fecha_limpia = fecha_seleccionada.split(" ")[0]
            marca_tiempo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Escribir en Google Sheets
            nueva_fila = [fecha_limpia, quien_entrega, quien_recibe, marca_tiempo]
            try:
                hoja_cambios.append_row(nueva_fila)
                st.success(f"✅ ¡Cambio guardado! {quien_recibe} lavará el {fecha_limpia}.")
                st.rerun() # Recarga la página para actualizar la tabla
            except Exception as e:
                st.error("Hubo un error al guardar en la base de datos.")