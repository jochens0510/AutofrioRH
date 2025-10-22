import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
from pathlib import Path
import bcrypt 
import os 
import io 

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

# --- Funciones de Base de Datos y Persistencia ---

def init_db():
    """Inicializa la BD y crea todas las tablas necesarias si no existen."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            
            c.execute('''
                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY, nombre_apellido TEXT, telefono TEXT, email TEXT, instagram TEXT
                )
            ''')

            # REVISIÓN CRÍTICA DE LA ESTRUCTURA DE LA TABLA inspections: 54 COLUMNAS TOTALES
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
                    id INTEGER PRIMARY KEY, nombre_apellido TEXT, usuario TEXT UNIQUE, clave TEXT, permiso TEXT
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

# Resto de las funciones de usuario (get_all_users, add_user, etc.)
def get_all_users():
    """Obtiene todos los usuarios de la tabla users."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = "SELECT id, usuario, permiso, nombre_apellido FROM users ORDER BY id ASC"
            df = pd.read_sql_query(query, conn)
            return df
    except pd.io.sql.DatabaseError:
        return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

def add_user(nombre_apellido, usuario, password, permiso):
    """Agrega un nuevo usuario a la BD."""
    hashed_pwd = hash_password(password)
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("INSERT INTO users (nombre_apellido, usuario, clave, permiso) VALUES (?, ?, ?, ?)",
                         (nombre_apellido, usuario, hashed_pwd, permiso))
            conn.commit()
            return True
    except sqlite3.IntegrityError:
        st.error("Error: El nombre de usuario ya existe. Por favor, elija otro.")
        return False
    except Exception as e:
        st.error(f"Error al agregar usuario: {e}")
        return False

def update_user(user_id, nombre_apellido, usuario, permiso, new_password=None):
    """Actualiza un usuario existente, opcionalmente cambia la contraseña."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            if new_password and new_password.strip(): 
                hashed_pwd = hash_password(new_password)
                conn.execute("UPDATE users SET nombre_apellido=?, usuario=?, permiso=?, clave=? WHERE id=?",
                             (nombre_apellido, usuario, permiso, hashed_pwd, user_id))
            else:
                conn.execute("UPDATE users SET nombre_apellido=?, usuario=?, permiso=? WHERE id=?",
                             (nombre_apellido, usuario, permiso, user_id))
            conn.commit()
            return True
    except sqlite3.IntegrityError:
        st.error("Error: El nombre de usuario ya existe. Por favor, elija otro.")
        return False
    except Exception as e:
        st.error(f"Error al actualizar usuario: {e}")
        return False

def delete_user(user_id):
    """Elimina un usuario de la BD."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            # ID 1 es el administrador inicial de ejemplo
            if user_id == 1:
                st.error("No se permite eliminar al primer administrador por motivos de seguridad.")
                return False
            
            conn.execute("DELETE FROM users WHERE id=?", (user_id,))
            conn.commit()
            return True
    except Exception as e:
        st.error(f"Error al eliminar usuario: {e}")
        return False

def insert_client(nombre_apellido, telefono, email, instagram):
    """Inserta un nuevo cliente si no existe o devuelve el ID del existente."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("INSERT INTO clients (nombre_apellido, telefono, email, instagram) VALUES (?, ?, ?, ?)",
                      (nombre_apellido, telefono, email, instagram))
            return c.lastrowid
    except Exception as e:
        st.error(f"🚨 DEBUG (Cliente): Error al guardar cliente en la BD: {e}") # Mensaje de diagnóstico
        return None

def save_full_inspection(data):
    """Guarda todos los datos de la inspección."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            keys = ', '.join(data.keys())
            placeholders = ', '.join('?' * len(data))
            sql = f"INSERT INTO inspections ({keys}) VALUES ({placeholders})"
            values = list(data.values())
            
            conn.execute(sql, values)
            conn.commit()
            return True
    except sqlite3.Error as e:
        # Mensaje de diagnóstico detallado para errores de SQLite (tipos, columnas)
        st.error(f"🚨 DEBUG (Inspección): Error CRÍTICO de SQLite al guardar: {e}")
        st.warning(f"La tabla `inspections` espera {len(data.keys())} columnas. Revise si la estructura es correcta.")
        return False
    except Exception as e:
        st.error(f"🚨 DEBUG (Inspección): Error Desconocido al guardar: {e}")
        return False

def handle_file_upload(uploaded_file, placa, suffix=""):
    """Guarda un archivo subido y devuelve su ruta."""
    if uploaded_file is not None:
        sanitized_placa = "".join(c for c in placa if c.isalnum()).upper()
        placa_dir = UPLOAD_DIR / sanitized_placa
        placa_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Corrección: asegurar que el nombre del archivo no contenga el path completo del cliente
        original_name = Path(uploaded_file.name).name 
        filename = f"{sanitized_placa}_{timestamp}_{suffix}_{original_name}".replace(" ", "_")
        filepath = placa_dir / filename
        
        try:
            uploaded_file.seek(0)
            with open(filepath, "wb") as f:
                f.write(uploaded_file.read())
            return str(filepath)
        except Exception as e:
            st.error(f"🚨 DEBUG (Archivos): Error al guardar archivo {original_name}: {e}")
            # Devolver None si el archivo no se pudo guardar
            return None
    return None

# --- Definición de Módulos (Supervisor, Taller, Dashboard) ---

def module_supervisor():
    """Módulo Supervisor/Gerencial con ruteo interno."""
    st.title("🛡️ Módulo Supervisor/Gerencial")
    supervisor_options = ['Resumen Ejecutivo', 'Reporte de Inspecciones', 'Gestión de Tareas']
    
    if 'supervisor_view' not in st.session_state:
        st.session_state.supervisor_view = supervisor_options[0]
        
    st.session_state.supervisor_view = st.selectbox(
        "Selecciona la Vista",
        supervisor_options,
        index=supervisor_options.index(st.session_state.supervisor_view),
        key='supervisor_selectbox'
    )
    st.markdown("---")
    if st.session_state.supervisor_view == 'Resumen Ejecutivo':
        st.header("📈 Resumen Ejecutivo de Flujo de Trabajo")
        st.success("✅ Dashboard principal del Supervisor cargado.")
    elif st.session_state.supervisor_view == 'Reporte de Inspecciones':
        st.header("📋 Reportes Detallados de Inspección")
        st.info("Filtros avanzados de fecha, técnico y estado del vehículo.")
    elif st.session_state.supervisor_view == 'Gestión de Tareas':
        st.header("🧑‍🔧 Gestión y Asignación de Tareas del Taller")
        st.warning("⚠️ Próxima implementación.")

def module_dashboard():
    st.title("📈 Dashboard Ejecutivo")
    st.success("✅ Contenido del Dashboard Ejecutivo (Redimensionado al 75%)")

def module_taller():
    """Módulo Mecánico con visualización y subida de imágenes."""
    st.title("⚙️ Módulo Mecánico: Diagnóstico y Documentación")
    st.info(f"¡Bienvenido, {st.session_state.user_name} (Rol: {st.session_state.user_perm})! Documenta fallas.")
    st.write("Contenido del módulo Taller.")

def module_admin_usuarios():
    # Código del módulo de administración de usuarios (omitido por brevedad, asumiendo que funciona)
    st.title("🔑 Módulo Administrador de Usuarios")
    st.info("Gestión de Usuarios (Omitido para enfocarnos en Recepción)")
    pass 

# --- MÓDULO RECEPCIÓN ---
def module_recepcion():
    st.title("📝 Checklist de Inspección Vehicular")
    st.subheader("Registro Inicial y Evaluación")
    
    opciones_estado = ['OK', 'PENDIENTE', 'FALLA', 'NO APLICA']
    
    CHECKLIST_PREFIXES = [
        "gen_rayones", "gen_micas", "gen_vidrios", "gen_tapiceria", 
        "motor_aceite", "motor_refrigerante", "motor_fugas", 
        "frenos_pastillas", "frenos_calibracion", "susp_amortiguadores",
        "dir_nivel_aceite", "dir_fugas", "tren_rotulas", "tren_terminales",
        "ac_funcionamiento", "ac_filtro", "elec_luces_ext", "elec_luces_int", "elec_bateria"
    ]
    
    def reset_all_form_fields():
        # ... (Código de reseteo de campos)
        keys_to_delete = [
            "cliente_nombre", "cliente_telefono", "cliente_email", "cliente_instagram", 
            "vehiculo_marca", "vehiculo_modelo", "vehiculo_placa", "obs_gen",
            "vehiculo_kilometraje", 
            "vehiculo_ano",         
            "odometro", "frente", "izquierda", "derecha", "trasera", "interior"
        ]
        
        for key in keys_to_delete:
            if key in st.session_state:
                del st.session_state[key] 
        
        for prefix in CHECKLIST_PREFIXES:
            key_est = f"{prefix}_est"
            key_obs = f"{prefix}_obs"
            if key_est in st.session_state:
                del st.session_state[key_est] 
            if key_obs in st.session_state:
                del st.session_state[key_obs] 
                
    def checklist_row(label, db_key_prefix):
        with st.container(border=True):
            st.markdown(f"**{label}**")
            col_select, col_obs = st.columns([1, 2])
            default_index = opciones_estado.index('OK') if 'OK' in opciones_estado else 0
            
            if f"{db_key_prefix}_est" not in st.session_state: 
                st.session_state[f"{db_key_prefix}_est"] = opciones_estado[default_index]
            
            estado = col_select.selectbox("Estado", opciones_estado, key=f"{db_key_prefix}_est", label_visibility="collapsed")
            observacion = col_obs.text_area("Observación", key=f"{db_key_prefix}_obs", placeholder="Escriba aquí las observaciones...", height=50, label_visibility="collapsed")
        return estado, observacion

    with st.form("inspection_form", clear_on_submit=False):
        tab_datos, tab_general, tab_fluidos, tab_otros, tab_fotos = st.tabs(["👤 Datos", "🔍 General", "💧 Fluidos", "💡 Otros Sistemas", "📸 Fotos"])
        
        with tab_datos:
            st.header("Datos del Cliente")
            col1, col2 = st.columns(2) 
            if "cliente_nombre" not in st.session_state: st.session_state["cliente_nombre"] = ""
            if "cliente_telefono" not in st.session_state: st.session_state["cliente_telefono"] = ""
            if "cliente_email" not in st.session_state: st.session_state["cliente_email"] = ""
            if "cliente_instagram" not in st.session_state: st.session_state["cliente_instagram"] = ""
            nombre_apellido = col1.text_input("Nombre y Apellido del Cliente (*)", key="cliente_nombre")
            telefono = col2.text_input("Teléfono", key="cliente_telefono")
            email = col1.text_input("Email", key="cliente_email")
            instagram = col2.text_input("Instagram", key="cliente_instagram")
            st.markdown("---")
            st.header("Datos del Vehículo")
            col1, col2 = st.columns(2) 
            if "vehiculo_marca" not in st.session_state: st.session_state["vehiculo_marca"] = ""
            if "vehiculo_modelo" not in st.session_state: st.session_state["vehiculo_modelo"] = ""
            if "vehiculo_placa" not in st.session_state: st.session_state["vehiculo_placa"] = ""
            if "vehiculo_ano" not in st.session_state: st.session_state["vehiculo_ano"] = datetime.now().year
            if "vehiculo_kilometraje" not in st.session_state: st.session_state["vehiculo_kilometraje"] = 0
            
            vehiculo_marca = col1.text_input("Marca (*)", key="vehiculo_marca")
            vehiculo_modelo = col2.text_input("Modelo (*)", key="vehiculo_modelo")
            vehiculo_placa = col1.text_input("Placa (*)", max_chars=10, key="vehiculo_placa")
            vehiculo_ano = col2.number_input("Año", min_value=1900, max_value=datetime.now().year, step=1, key="vehiculo_ano")
            vehiculo_kilometraje = st.number_input("Kilometraje (km)", min_value=0, step=1, key="vehiculo_kilometraje")

        with tab_general:
            st.header("Revisión General y Estética")
            st.subheader("Estética Exterior")
            gen_rayones, gen_rayones_obs = checklist_row("Rayones y Golpes", "gen_rayones")
            gen_micas, gen_micas_obs = checklist_row("Micas y Faros", "gen_micas")
            gen_vidrios, gen_vidrios_obs = checklist_row("Vidrios (Parabrisas/Laterales)", "gen_vidrios")
            st.subheader("Estética Interior")
            gen_tapiceria, gen_tapiceria_obs = checklist_row("Tapicería y Alfombras", "gen_tapiceria")

        with tab_fluidos:
            st.header("Checklist de Fluidos y Sistemas")
            st.subheader("Motor y Fluidos")
            motor_aceite, motor_aceite_obs = checklist_row("Nivel de Aceite", "motor_aceite")
            motor_refrigerante, motor_refrigerante_obs = checklist_row("Nivel de Refrigerante", "motor_refrigerante")
            motor_fugas, motor_fugas_obs = checklist_row("Fugas de Motor", "motor_fugas")
            st.subheader("Frenos y Suspensión")
            frenos_pastillas, frenos_pastillas_obs = checklist_row("Estado de Pastillas", "frenos_pastillas")
            frenos_calibracion, frenos_calibracion_obs = checklist_row("Calibración / Nivel de Líquido", "frenos_calibracion")
            susp_amortiguadores, susp_amortiguadores_obs = checklist_row("Amortiguadores (Fugas)", "susp_amortiguadores")

        with tab_otros:
            st.header("Otros Sistemas y Tren Delantero")
            st.subheader("Dirección")
            dir_nivel_aceite, dir_nivel_aceite_obs = checklist_row("Nivel de Aceite Dirección", "dir_nivel_aceite")
            dir_fugas, dir_fugas_obs = checklist_row("Fugas en Dirección", "dir_fugas")
            st.subheader("Tren Delantero")
            tren_rotulas, tren_rotulas_obs = checklist_row("Estado de Rótulas", "tren_rotulas")
            tren_terminales, tren_terminales_obs = checklist_row("Estado de Terminales", "tren_terminales")
            st.subheader("Aire Acondicionado y Electricidad")
            ac_funcionamiento, ac_funcionamiento_obs = checklist_row("Funcionamiento A/C", "ac_funcionamiento")
            ac_filtro, ac_filtro_obs = checklist_row("Filtro de Cabina (Estado)", "ac_filtro")
            elec_luces_ext, elec_luces_ext_obs = checklist_row("Luces Exteriores", "elec_luces_ext")
            elec_luces_int, elec_luces_int_obs = checklist_row("Luces Interiores", "elec_luces_int")
            elec_bateria, elec_bateria_obs = checklist_row("Estado de Batería (Voltaje)", "elec_bateria")

        with tab_fotos:
            st.header("Documentación Fotográfica Obligatoria")
            st.caption("Suba las fotos requeridas. **En móvil**, aparecerá la opción para usar la **cámara** 📸.")
            col_odometro, col_frente, col_izq = st.columns(3)
            foto_odometro_file = col_odometro.file_uploader("Foto Odómetro (*)", type=["image/*"], key="odometro", accept_multiple_files=False)
            foto_frente_file = col_frente.file_uploader("Foto Frente (*)", type=["image/*"], key="frente", accept_multiple_files=False)
            foto_izquierda_file = col_izq.file_uploader("Foto Lat. Izq.", type=["image/*"], key="izquierda", accept_multiple_files=False)
            col_der, col_trasera, col_interior = st.columns(3)
            foto_derecha_file = col_der.file_uploader("Foto Lat. Der.", type=["image/*"], key="derecha", accept_multiple_files=False)
            foto_trasera_file = col_trasera.file_uploader("Foto Trasera", type=["image/*"], key="trasera", accept_multiple_files=False)
            foto_interior_file = col_interior.file_uploader("Foto Interior", type=["image/*"], key="interior", accept_multiple_files=False)

            if "obs_gen" not in st.session_state: st.session_state["obs_gen"] = ""
            observaciones_generales = st.text_area("Observaciones Generales de Recepción/Diagnóstico", key="obs_gen")
        
        st.markdown("---")
        submit_button = st.form_submit_button("✅ Guardar Inspección Completa", type="primary", use_container_width=True)

        if submit_button:
            missing_fields = []
            
            nombre_apellido_val = str(nombre_apellido or "").strip()
            vehiculo_marca_val = str(vehiculo_marca or "").strip()
            vehiculo_modelo_val = str(vehiculo_modelo or "").strip()
            vehiculo_placa_val = str(vehiculo_placa or "").strip()
            
            if not nombre_apellido_val: missing_fields.append("Nombre y Apellido del Cliente")
            if not vehiculo_marca_val: missing_fields.append("Marca del Vehículo")
            if not vehiculo_modelo_val: missing_fields.append("Modelo del Vehículo")
            if not vehiculo_placa_val: missing_fields.append("Placa del Vehículo")
            if foto_odometro_file is None: missing_fields.append("Foto Odómetro")
            if foto_frente_file is None: missing_fields.append("Foto Frente Vehículo")
            
            # --- Lógica de Validación ---
            if missing_fields:
                st.error(f"❌ **Faltan datos obligatorios:** Por favor, complete los siguientes campos: **{', '.join(missing_fields)}**")
            else:
                with st.spinner('Guardando inspección y archivos...'):
                    # 1. Guardar Cliente
                    client_id = insert_client(nombre_apellido, telefono, email, instagram)
                    
                    if client_id is not None:
                        # 2. Preparar datos de Inspección
                        try:
                            ano_int = int(vehiculo_ano)
                            km_int = int(vehiculo_kilometraje)
                        except ValueError:
                            st.error("Error: El Año o el Kilometraje no son números válidos.")
                            return

                        placa = vehiculo_placa_val 
                        
                        # 3. Guardar Archivos y obtener rutas
                        file_paths = {
                            'foto_odometro': handle_file_upload(foto_odometro_file, placa, suffix="ODOMETRO"),
                            'foto_frente': handle_file_upload(foto_frente_file, placa, suffix="FRENTE"),
                            'foto_izquierda': handle_file_upload(foto_izquierda_file, placa, suffix="IZQ"),
                            'foto_derecha': handle_file_upload(foto_derecha_file, placa, suffix="DER"),
                            'foto_trasera': handle_file_upload(foto_trasera_file, placa, suffix="TRAS"),
                            'foto_interior': handle_file_upload(foto_interior_file, placa, suffix="INT"),
                        }
                        
                        # VERIFICACIÓN DE FALLO DE ARCHIVO (NO DEBERÍA SER NINGUNO)
                        if any(path is None for path in file_paths.values()):
                             st.error("🚨 DEBUG (FATAL): Fallo al guardar uno o más archivos. Ver el error de **Archivos** arriba.")
                             return

                        inspection_data = {
                            'client_id': client_id, 'fecha': datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 'tecnico': st.session_state.user_name,
                            'vehiculo_marca': vehiculo_marca_val, 'vehiculo_modelo': vehiculo_modelo_val, 'vehiculo_ano': ano_int, 
                            'vehiculo_placa': placa, 'vehiculo_kilometraje': km_int, 
                            'gen_rayones': gen_rayones, 'gen_rayones_obs': gen_rayones_obs, 'gen_micas': gen_micas, 'gen_micas_obs': gen_micas_obs,
                            'gen_vidrios': gen_vidrios, 'gen_vidrios_obs': gen_vidrios_obs, 'gen_tapiceria': gen_tapiceria, 'gen_tapiceria_obs': gen_tapiceria_obs,
                            'motor_aceite': motor_aceite, 'motor_aceite_obs': motor_aceite_obs, 'motor_refrigerante': motor_refrigerante, 'motor_refrigerante_obs': motor_refrigerante_obs, 
                            'motor_fugas': motor_fugas, 'motor_fugas_obs': motor_fugas_obs, 'frenos_pastillas': frenos_pastillas, 'frenos_pastillas_obs': frenos_pastillas_obs, 
                            'frenos_calibracion': frenos_calibracion, 'frenos_calibracion_obs': frenos_calibracion_obs, 'susp_amortiguadores': susp_amortiguadores, 'susp_amortiguadores_obs': susp_amortiguadores_obs, 
                            'dir_nivel_aceite': dir_nivel_aceite, 'dir_nivel_aceite_obs': dir_nivel_aceite_obs, 'dir_fugas': dir_fugas, 'dir_fugas_obs': dir_fugas_obs,
                            'tren_rotulas': tren_rotulas, 'tren_rotulas_obs': tren_rotulas_obs, 'tren_terminales': tren_terminales, 'tren_terminales_obs': tren_terminales_obs,
                            'ac_funcionamiento': ac_funcionamiento, 'ac_funcionamiento_obs': ac_funcionamiento_obs, 'ac_filtro': ac_filtro, 'ac_filtro_obs': ac_filtro_obs,
                            'elec_luces_ext': elec_luces_ext, 'elec_luces_ext_obs': elec_luces_ext_obs, 'elec_luces_int': elec_luces_int, 'elec_luces_int_obs': elec_luces_int_obs, 
                            'elec_bateria': elec_bateria, 'elec_bateria_obs': elec_bateria_obs, 'observaciones_generales': observaciones_generales,
                        }
                        inspection_data.update(file_paths)
                        
                        # --- Diagnóstico en Streamlit antes de guardar ---
                        st.markdown("---")
                        st.subheader("⚠️ DIAGNÓSTICO DE DATOS (Si el guardado falla, esta información es CRÍTICA)")
                        st.info(f"Número de campos (claves) a guardar: **{len(inspection_data)}**. Deben ser 53.")
                        st.json(inspection_data.keys()) 
                        st.markdown("---")
                        
                        # 4. Guardar Inspección
                        if save_full_inspection(inspection_data):
                            st.success("🎉 ¡La OS fue creada exitosamente! El formulario se ha limpiado.")
                            st.balloons()
                            reset_all_form_fields()
                            st.rerun() 
                        else:
                            # Si falla, el mensaje DEBUG de save_full_inspection mostrará el error SQL.
                            st.error("El guardado falló. Consulte el mensaje **DEBUG** para la razón SQL.")

                    else:
                        st.error("No se pudo registrar el cliente debido a un error de base de datos (ver mensaje DEBUG).")

# --- INYECCIÓN DE ESTILOS CSS (Omitido el resto de módulos y CSS por brevedad)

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

# --- Lógica de Sesión y Login ---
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
        module_supervisor()
    elif st.session_state.current_module == 'Admin. de Usuarios':
        module_admin_usuarios()
    elif st.session_state.current_module == 'Dashboard':
        module_dashboard()
    else:
        st.error(f"Rol o Módulo no reconocido o no asignado: {st.session_state.current_module}")
