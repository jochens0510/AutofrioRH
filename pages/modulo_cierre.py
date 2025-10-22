import streamlit as st
import sqlite3
import pandas as pd
import os
import sys

# Asegurarse de que el directorio principal esté en el path para acceder a DB_FILE
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importar configuración de app.py (Base de datos)
DB_FILE = 'taller_data.db'

# --- Funciones de Base de Datos ---

def get_pending_approval_or_work():
    """Obtiene órdenes de servicio en estado 'Presupuesto Finalizado, En Espera de Aprobación' 
       y 'Aprobado, En Taller'."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = """
                SELECT 
                    os.id AS os_id, 
                    os.estado AS estado_actual,
                    os.vehiculo_placa AS placa,
                    os.presupuesto_final_cliente AS presupuesto,
                    c.nombre_apellido AS cliente
                FROM ordenes_servicio os
                JOIN clients c ON os.client_id = c.id
                WHERE os.estado IN ('Presupuesto Finalizado, En Espera de Aprobación', 'Aprobado, En Taller')
                ORDER BY os.id ASC
            """
            df = pd.read_sql_query(query, conn)
        return df
    except Exception as e:
        st.error(f"Error al cargar las OS pendientes de gestión: {e}")
        return pd.DataFrame()

def get_os_details_for_closure(os_id):
    """Obtiene los detalles clave de la OS y el presupuesto."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = """
                SELECT 
                    os.id, 
                    os.estado,
                    os.vehiculo_marca,
                    os.vehiculo_modelo,
                    os.vehiculo_placa,
                    os.solicitud_cliente,
                    os.diagnostico_mecanico,
                    os.pasos_reparacion_propuestos,
                    os.recambios_propuestos,
                    os.presupuesto_final_cliente,
                    c.nombre_apellido AS cliente_nombre,
                    c.telefono AS cliente_telefono
                FROM ordenes_servicio os
                JOIN clients c ON os.client_id = c.id
                WHERE os.id = ?
            """
            df = pd.read_sql_query(query, conn, params=(os_id,))
        return df.iloc[0].to_dict() if not df.empty else None
    except Exception as e:
        st.error(f"Error al obtener detalles de OS {os_id}: {e}")
        return None

def update_os_status(os_id, new_status):
    """Actualiza el estado de la Orden de Servicio."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("""
                UPDATE ordenes_servicio 
                SET estado = ?
                WHERE id = ?
            """, (new_status, os_id))
            conn.commit()
        return True
    except Exception as e:
        st.error(f"Error al actualizar el estado de la OS: {e}")
        return False

# --- Lógica de la Página ---

if 'logged_in' not in st.session_state or not st.session_state.logged_in:
    st.warning("Por favor, inicia sesión en la página principal para acceder a los módulos.")
elif st.session_state.user_perm not in ['Recepcion', 'Administrador']:
    st.error("No tienes permiso para acceder al Módulo de Aprobación/Cierre.")
else:
    st.title("💸 Módulo 4: Aprobación y Cierre de Órdenes de Servicio")
    st.caption("Gestiona la aprobación del cliente y marca las OS como terminadas.")
    
    # 1. Selección de OS Pendiente de Aprobación o Cierre
    pending_df = get_pending_approval_or_work()
    
    if pending_df.empty:
        st.info("🎉 No hay Órdenes de Servicio pendientes de aprobación o cierre.")
    else:
        # Crea una lista de opciones para el selectbox
        os_options = pending_df.apply(lambda row: f"OS N° {row['os_id']} ({row['estado_actual'].split(',')[0].strip()}) - {row['placa']} (${row['presupuesto']:.2f})", axis=1).tolist()
        
        selected_option = st.selectbox(
            "Selecciona una Orden de Servicio para gestionar:",
            options=['Selecciona una OS...'] + os_options,
            key="os_select_closure"
        )
        
        if selected_option != 'Selecciona una OS...':
            # Extraer el ID de la OS
            selected_os_id = int(selected_option.split(' ')[2])
            
            # Obtener detalles de la OS
            os_details = get_os_details_for_closure(selected_os_id)
            
            if os_details:
                st.markdown("---")
                st.subheader(f"Gestión de OS N° {selected_os_id}")
                
                # --- Información Resumen de la OS ---
                with st.container(border=True):
                    col1, col2, col3 = st.columns(3)
                    col1.metric("Vehículo", f"{os_details['vehiculo_marca']} {os_details['vehiculo_modelo']}")
                    col2.metric("Placa", os_details['vehiculo_placa'])
                    col3.metric("Presupuesto Final", f"${os_details['presupuesto_final_cliente']:.2f}")
                    
                    st.warning(f"ESTADO ACTUAL: {os_details['estado']}")

                    st.markdown("---")
                    st.caption("Diagnóstico y Piezas Clave:")
                    st.markdown(f"**Diagnóstico:** {os_details['diagnostico_mecanico'][:50]}...")
                    st.markdown(f"**Recambios:** {os_details['recambios_propuestos'][:50]}...")


                # --- Formulario de Gestión de Aprobación/Cierre (Módulo 4) ---
                with st.form(key='closure_form'):
                    
                    st.header("⚙️ Gestión de Estado")
                    
                    current_status = os_details['estado']
                    
                    # Lógica de Transición de Estado
                    if current_status == 'Presupuesto Finalizado, En Espera de Aprobación':
                        st.subheader("Paso 1: Aprobación del Cliente")
                        
                        # Botones para la aprobación
                        col_aprob, col_rech = st.columns(2)
                        
                        if col_aprob.form_submit_button("✅ Cliente APROBÓ el Presupuesto", type="primary", use_container_width=True):
                            if update_os_status(selected_os_id, 'Aprobado, En Taller'):
                                st.success("Estado cambiado: ¡Trabajo en Taller! (Ahora espera finalización)")
                                st.rerun()
                            
                        if col_rech.form_submit_button("❌ Cliente RECHAZÓ el Presupuesto", type="secondary", use_container_width=True):
                            if update_os_status(selected_os_id, 'Rechazado/Cancelado'):
                                st.error("Estado cambiado: OS Cancelada.")
                                st.rerun()

                    elif current_status == 'Aprobado, En Taller':
                        st.subheader("Paso 2: Finalización del Trabajo")
                        
                        # Botón para el cierre final
                        if st.form_submit_button("🏁 Trabajo COMPLETADO y Vehículo ENTREGADO", type="primary", use_container_width=True):
                            if update_os_status(selected_os_id, 'CERRADA - Entregado al Cliente'):
                                st.balloons()
                                st.success("¡OS CERRADA! El ciclo de trabajo ha finalizado.")
                                st.rerun()
                    else:
                        st.info(f"El estado actual ({current_status}) no requiere acción en este módulo.")
                    
                    # Botón de "Mantener Estado" para evitar advertencia de Streamlit en el form
                    st.form_submit_button("🔄 No Cambiar Estado", type="secondary", use_container_width=True)
