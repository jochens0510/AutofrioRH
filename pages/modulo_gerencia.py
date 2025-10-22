import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
from pathlib import Path
import bcrypt 
import os 

# --- Configuración Global ---
DB_FILE = 'checklist_data.db'
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True) 
LOGO_FILE = "logo.png" 

# --- Utilidades de Seguridad ---
def hash_password(password):
    """Genera un hash bcrypt de la contraseña."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def check_password(password, hashed_password):
    """Verifica si la contraseña coincide con el hash almacenado."""
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))
    except ValueError:
        return False

# --- Funciones de Base de Datos y Inicialización ---

def init_db():
    """Inicializa la BD y crea todas las tablas necesarias si no existen."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            
            c.execute('''
                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY, 
                    nombre_apellido TEXT, 
                    telefono TEXT, 
                    email TEXT, 
                    instagram TEXT
                )
            ''')

            c.execute('''
                CREATE TABLE IF NOT EXISTS inspections (
                    id INTEGER PRIMARY KEY, client_id INTEGER, fecha TEXT, tecnico TEXT, vehiculo_marca TEXT, 
                    vehiculo_modelo TEXT, vehiculo_ano INTEGER, vehiculo_placa TEXT, vehiculo_kilometraje INTEGER,
                    gen_rayones TEXT, gen_rayones_obs TEXT, gen_micas TEXT, gen_micas_obs TEXT, 
                    gen_vidrios TEXT, gen_vidrios_obs TEXT, gen_tapiceria TEXT, gen_tapiceria_obs TEXT,
                    foto_odometro TEXT, foto_frente TEXT, foto_izquierda TEXT, foto_derecha TEXT, foto_trasera TEXT, foto_interior TEXT,
                    motor_aceite TEXT, motor_aceite_obs TEXT, motor_refrigerante TEXT, motor_refrigerante_obs TEXT, motor_fugas TEXT, motor_fugas_obs TEXT,
                    frenos_pastillas TEXT, frenos_pastillas_obs TEXT, frenos_calibracion TEXT, frenos_calibracion_obs TEXT,
                    susp_amortiguadores TEXT, susp_amortiguadores_obs TEXT, dir_nivel_aceite TEXT, dir_nivel_aceite_obs TEXT, dir_fugas TEXT, dir_fugas_obs TEXT,
                    tren_rotulas TEXT, tren_rotulas_obs TEXT, tren_terminales TEXT, tren_terminales_obs TEXT,
                    ac_funcionamiento TEXT, ac_funcionamiento_obs TEXT, ac_filtro TEXT, ac_filtro_obs TEXT,
                    elec_luces_ext TEXT, elec_luces_ext_obs TEXT, elec_luces_int TEXT, elec_luces_int_obs TEXT, elec_bateria TEXT, elec_bateria_obs TEXT,
                    observaciones_generales TEXT, FOREIGN KEY (client_id) REFERENCES clients (id)
                )
            ''')
            
            c.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY, 
                    nombre_apellido TEXT, 
                    usuario TEXT UNIQUE, 
                    clave TEXT, 
                    permiso TEXT
                )
            ''')
            
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al inicializar la base de datos: {e}")
        return False


def insert_initial_users():
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM users")
            if c.fetchone()[0] == 0:
                initial_users = [
                    ('Jose Manuel Salazar', 'jmsalazar', hash_password('Jm1234567*'), 'Administrador'),
                    ('Humberto Moreno', 'hmoreno', hash_password('Hm1234567*'), 'Administrador'),
                    ('Rafael', 'rafael', hash_password('R1234567*'), 'Supervision'), 
                    ('Secretaria', 'secretaria', hash_password('S1234567*'), 'Recepcion'), 
                    ('Mecanico Jefe', 'mecanico', hash_password('T1234567*'), 'Taller') 
                ]
                c.executemany("INSERT INTO users (nombre_apellido, usuario, clave, permiso) VALUES (?, ?, ?, ?)", initial_users)
                conn.commit()
    except Exception:
        pass 

def check_login(username, password):
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("SELECT nombre_apellido, clave, permiso FROM users WHERE usuario = ?", (username,))
            result = c.fetchone()
        if result:
            nombre_apellido, hashed_password, permiso = result
            if check_password(password, hashed_password):
                return nombre_apellido, permiso
        return None 
    except Exception:
        return None

def get_inspection_by_placa(placa):
    """Busca la última inspección por placa y devuelve los datos y la lista de rutas de fotos."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = f"""
                SELECT * FROM inspections i
                JOIN clients c ON i.client_id = c.id
                WHERE i.vehiculo_placa = ?
                ORDER BY i.id DESC LIMIT 1
            """
            df = pd.read_sql_query(query, conn, params=(placa,))
            
            if df.empty:
                return None, {}

            inspection_data = df.iloc[0].to_dict()
            
            foto_rutas = {
                'Odómetro': inspection_data.get('foto_odometro'),
                'Frente': inspection_data.get('foto_frente'),
                'Lateral Izquierdo': inspection_data.get('foto_izquierda'),
                'Lateral Derecho': inspection_data.get('foto_derecha'),
                'Trasera': inspection_data.get('foto_trasera'),
                'Interior': inspection_data.get('foto_interior'),
            }
            valid_foto_rutas = {k: v for k, v in foto_rutas.items() if v and os.path.exists(v)}
            
            return inspection_data, valid_foto_rutas
            
    except Exception as e:
        st.error(f"Error al buscar inspección en BD: {e}")
        return None, {}
        
def handle_file_upload(uploaded_file, placa, suffix=""):
    """Guarda un archivo subido y devuelve su ruta, usando la placa como subdirectorio."""
    if uploaded_file is not None:
        sanitized_placa = "".join(c for c in placa if c.isalnum()).upper()
        placa_dir = UPLOAD_DIR / sanitized_placa
        placa_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{sanitized_placa}_{timestamp}_{suffix}_{uploaded_file.name}".replace(" ", "_")
        filepath = placa_dir / filename
        
        try:
            with open(filepath, "wb") as f:
                f.write(uploaded_file.getbuffer())
            return str(filepath)
        except Exception as e:
            st.error(f"Error al guardar archivo {uploaded_file.name}: {e}")
            return None
    return None

# --- Definición de Módulos ---
def module_recepcion():
    st.title("📝 Módulo 1: Checklist de Inspección Vehicular")
    st.info("Contenido del módulo de Recepción (Redimensionado al 75%)")

def module_admin_usuarios():
    st.title("🔑 Módulo Administrador de Usuarios")
    st.warning("⚠️ Contenido del módulo de Administrador de Usuarios (Redimensionado al 75%)")
def module_dashboard():
    st.title("📈 Dashboard Ejecutivo")
    st.success("✅ Contenido del Dashboard Ejecutivo (Redimensionado al 75%)")

# =========================================================
# === MÓDULO SUPERVISOR/GERENCIAL (CORREGIDO) =============
# =========================================================

def module_supervisor():
    """Módulo Supervisor/Gerencial con ruteo interno."""
    st.title("🛡️ Módulo Supervisor/Gerencial")
    
    # 1. Definir opciones de navegación interna
    supervisor_options = ['Resumen Ejecutivo', 'Reporte de Inspecciones', 'Gestión de Tareas']
    
    # Inicializar o cargar la vista interna
    if 'supervisor_view' not in st.session_state:
        st.session_state.supervisor_view = supervisor_options[0]
        
    st.session_state.supervisor_view = st.selectbox(
        "Selecciona la Vista",
        supervisor_options,
        index=supervisor_options.index(st.session_state.supervisor_view),
        key='supervisor_selectbox' # Clave única para evitar conflictos
    )

    st.markdown("---")
    
    # 2. Ruteo interno basado en la selección
    if st.session_state.supervisor_view == 'Resumen Ejecutivo':
        st.header("📈 Resumen Ejecutivo de Flujo de Trabajo")
        st.write("Aquí irían métricas clave: Vehículos en Recepción, en Taller, Pendientes de Pago, Tiempos promedio, etc.")
        st.success("✅ Dashboard principal del Supervisor cargado.")
        
    elif st.session_state.supervisor_view == 'Reporte de Inspecciones':
        st.header("📋 Reportes Detallados de Inspección")
        st.write("Permite filtrar y descargar el historial completo de inspecciones realizadas.")
        st.info("Filtros avanzados de fecha, técnico y estado del vehículo.")
        
    elif st.session_state.supervisor_view == 'Gestión de Tareas':
        st.header("🧑‍🔧 Gestión y Asignación de Tareas del Taller")
        st.write("Vista para supervisar el avance de los mecánicos y reasignar prioridades.")
        st.warning("⚠️ Próxima implementación de drag-and-drop para tareas.")

# =========================================================
# === MÓDULO MECÁNICO/TALLER
# =========================================================

def module_taller():
    """Módulo Mecánico con visualización y subida de imágenes."""
    st.title("⚙️ Módulo Mecánico: Diagnóstico y Documentación")
    st.info(f"¡Bienvenido, {st.session_state.user_name} (Rol: {st.session_state.user_perm})! Documenta fallas.")

    with st.form("placa_form"):
        placa = st.text_input("Ingresa la Placa del Vehículo", max_chars=10).upper().strip()
        search_button = st.form_submit_button("Buscar Inspección", type="primary")

    if search_button and placa:
        inspection_data, foto_rutas = get_inspection_by_placa(placa)

        if inspection_data:
            st.session_state['current_placa'] = placa
            st.session_state['current_inspection'] = inspection_data
            st.session_state['current_fotos_recepcion'] = foto_rutas
            
        else:
            st.warning(f"No se encontró ninguna inspección para la placa **{placa}**.")
            if 'current_placa' in st.session_state:
                del st.session_state['current_placa']
                
    if 'current_placa' in st.session_state:
        placa = st.session_state['current_placa']
        inspection_data = st.session_state['current_inspection']
        foto_rutas = st.session_state['current_fotos_recepcion']

        st.subheader(f"Vehículo Seleccionado: {inspection_data['vehiculo_marca']} {inspection_data['vehiculo_modelo']} (Placa: {placa})")
        st.markdown(f"**Cliente:** {inspection_data.get('nombre_apellido')} | **Recepción:** {inspection_data.get('tecnico')} ({inspection_data.get('fecha')})")
        st.markdown("---")

        st.header("📸 Fotos de Recepción (Estado inicial)")
        if foto_rutas:
            num_cols = min(len(foto_rutas), 3)
            cols = st.columns(num_cols)
            
            for i, (label, path) in enumerate(foto_rutas.items()):
                try:
                    cols[i % num_cols].image(path, caption=label, use_container_width=True)
                except Exception as e:
                    cols[i % num_cols].error(f"Error al cargar {label}: {e}")
        else:
            st.warning("No hay fotos registradas en la inspección inicial para esta placa.")

        st.header("🛠️ Documentación del Taller (Fallas / Evidencia de trabajo)")

        with st.form("taller_fotos_form", clear_on_submit=True):
            st.markdown("**Sube una o varias fotos de fallas o trabajos realizados (max 5MB por archivo).**")
            
            uploaded_files = st.file_uploader(
                "Selecciona imágenes para subir", 
                type=['jpg', 'jpeg', 'png'], 
                accept_multiple_files=True
            )
            
            obs_taller = st.text_area("Observaciones del Mecánico", key="obs_taller_upload")
            
            submit_taller = st.form_submit_button("Guardar Fotos de Taller", type="primary")

            if submit_taller and uploaded_files:
                with st.spinner(f"Guardando {len(uploaded_files)} fotos de taller..."):
                    saved_count = 0
                    for file in uploaded_files:
                        filepath = handle_file_upload(file, placa, suffix="TALLER")
                        if filepath:
                            saved_count += 1
                    
                    if saved_count > 0:
                        st.success(f"✅ Se guardaron {saved_count} imágenes nuevas para la placa {placa}.")
                    else:
                        st.error("❌ No se pudo guardar ninguna imagen. Revisa los archivos.")
                st.rerun() 

        st.subheader("Fotos de Taller Existentes")
        
        sanitized_placa = "".join(c for c in placa if c.isalnum()).upper()
        placa_dir = UPLOAD_DIR / sanitized_placa
        
        taller_photos = [f for f in os.listdir(placa_dir) if "TALLER" in f.upper()]
        
        if taller_photos:
            st.info(f"Se encontraron **{len(taller_photos)}** fotos subidas por Taller para esta placa.")
            
            recent_taller_photos = sorted(taller_photos, reverse=True)[:6]
            
            cols = st.columns(3)
            for i, filename in enumerate(recent_taller_photos):
                path = placa_dir / filename
                cols[i % 3].image(str(path), caption=f"Taller: {filename.split('_')[-1].split('.')[0]}", use_container_width=True)
        else:
            st.caption("Aún no hay fotos subidas por el área de Taller.")


# =========================================================
# === INYECCIÓN DE ESTILOS CSS ============================
# =========================================================

def hide_sidebar_css():
    """Inyecta CSS para ocultar completamente el sidebar en la pantalla de Login."""
    hide_style = """
        <style>
        section[data-testid="stSidebar"] {
            display: none !important;
        }
        [data-testid="collapsed-sidebar"] {
            display: none !important;
        }
        </style>
    """
    st.markdown(hide_style, unsafe_allow_html=True)

def apply_scaling_css():
    """Inyecta CSS para reducir el tamaño de la aplicación al 75%."""
    scaling_style = """
        <style>
        .main {
            transform: scale(0.75);
            transform-origin: top left;
            width: 133.33%; 
            max-width: 133.33%;
        }
        div[data-testid="stVerticalBlock"] {
            padding-top: 0px !important;
        }
        </style>
    """
    st.markdown(scaling_style, unsafe_allow_html=True)


# =========================================================
# === LÓGICA PRINCIPAL Y RUTEO ==============================
# =========================================================

# Inicialización robusta
if init_db():
    insert_initial_users()
    
st.set_page_config(page_title="Checklist Vehicular Pro", layout="wide") 

if 'current_module' not in st.session_state:
    st.session_state.current_module = 'Dashboard' 
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False

# --- Lógica de Sesión y Login (INICIO DIRECTO) ---
if not st.session_state.logged_in:
    hide_sidebar_css()
    
    col1, col2, col3 = st.columns([1, 4, 1])
    with col2:
        try:
            st.image(LOGO_FILE, width=125, use_container_width=True) 
        except FileNotFoundError:
            st.error(f"No se encontró el archivo de logo: {LOGO_FILE}. Revisa el nombre.")

    st.title("🔐 Control de Acceso")
    st.markdown("---")
    with st.form("login_form"):
        username = st.text_input("Usuario")
        password = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Ingresar", type="primary"):
            login_result = check_login(username, password)
            if login_result:
                st.session_state.logged_in = True
                st.session_state.user_name, st.session_state.user_perm = login_result
                
                if st.session_state.user_perm == 'Recepcion':
                    st.session_state.current_module = 'Recepción'
                elif st.session_state.user_perm == 'Taller':
                    st.session_state.current_module = 'Mecánico'
                elif st.session_state.user_perm in ['Supervision', 'Administrador']:
                    st.session_state.current_module = 'Dashboard' 
                    
                st.rerun()
            else:
                st.error("Usuario o contraseña incorrectos.")
else:
    # --- Zona de aplicación redimensionada y navegación ---
    apply_scaling_css() 

    st.sidebar.subheader(f"👋 {st.session_state.user_name}") 
    st.sidebar.caption(f"Rol: {st.session_state.user_perm}")

    permiso = st.session_state.user_perm
    opciones_menu = []

    if permiso == 'Administrador':
        opciones_menu = ['Dashboard', 'Recepción', 'Mecánico', 'Supervisor', 'Admin. de Usuarios']
    elif permiso == 'Supervision':
        opciones_menu = ['Supervisor', 'Recepción']
    
    if opciones_menu:
        st.session_state.current_module = st.sidebar.radio(
            "Navegación de Módulos",
            opciones_menu,
            index=opciones_menu.index(st.session_state.current_module) if st.session_state.current_module in opciones_menu else 0
        )
    elif permiso == 'Recepcion':
        st.session_state.current_module = 'Recepción'
        st.sidebar.write("Módulo Activo: Checklist de Inspección")
    elif permiso == 'Taller':
        st.session_state.current_module = 'Mecánico'
        st.sidebar.write("Módulo Activo: Tareas de Taller")
    
    if st.sidebar.button("Cerrar Sesión", type="primary"):
        st.session_state.logged_in = False
        st.session_state.current_module = 'Dashboard' 
        st.rerun()

    st.markdown("---")
    
    # --- BLOQUE DE RUTEO PRINCIPAL ---
    if st.session_state.current_module == 'Recepción':
        module_recepcion()
    elif st.session_state.current_module == 'Mecánico':
        module_taller()
    elif st.session_state.current_module == 'Supervisor':
        module_supervisor() # Ahora tiene ruteo interno
    elif st.session_state.current_module == 'Admin. de Usuarios':
        module_admin_usuarios()
    elif st.session_state.current_module == 'Dashboard':
        module_dashboard()
    else:
        st.error(f"Rol o Módulo no reconocido o no asignado: {st.session_state.current_module}")
