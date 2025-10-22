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

def get_pending_budgets():
    """Obtiene órdenes de servicio en estado 'Diagnóstico Completo, En espera de Presupuesto'."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = """
                SELECT 
                    os.id AS os_id, 
                    os.vehiculo_placa AS placa,
                    os.solicitud_cliente AS solicitud,
                    c.nombre_apellido AS cliente
                FROM ordenes_servicio os
                JOIN clients c ON os.client_id = c.id
                WHERE os.estado = 'Diagnóstico Completo, En espera de Presupuesto'
                ORDER BY os.fecha ASC
            """
            df = pd.read_sql_query(query, conn)
        return df
    except Exception as e:
        st.error(f"Error al cargar las OS pendientes de presupuesto: {e}")
        return pd.DataFrame()

def get_os_details_for_budget(os_id):
    """Obtiene detalles de la OS, incluyendo el diagnóstico del mecánico."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            query = """
                SELECT 
                    os.*, 
                    c.nombre_apellido AS cliente_nombre,
                    c.telefono AS cliente_telefono,
                    c.email AS cliente_email
                FROM ordenes_servicio os
                JOIN clients c ON os.client_id = c.id
                WHERE os.id = ?
            """
            df = pd.read_sql_query(query, conn, params=(os_id,))
        return df.iloc[0].to_dict() if not df.empty else None
    except Exception as e:
        st.error(f"Error al obtener detalles de OS {os_id}: {e}")
        return None

def update_os_with_budget(os_id, recambios, costo_mo, presupuesto_final):
    """Actualiza la OS con los datos de presupuesto y cambia el estado."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            c = conn.cursor()
            c.execute("""
                UPDATE ordenes_servicio 
                SET 
                    recambios_propuestos = ?, 
                    costo_mano_obra = ?,
                    presupuesto_final_cliente = ?,
                    estado = 'Presupuesto Finalizado, En Espera de Aprobación'
                WHERE id = ?
            """, (recambios, costo_mo, presupuesto_final, os_id))
            conn.commit()
        return True
    except Exception as e:
        st.error(f"Error al guardar el presupuesto: {e}")
        return False

# --- Lógica de la Página ---

if 'logged_in' not in st.session_state or not st.session_state.logged_in:
    st.warning("Por favor, inicia sesión en la página principal para acceder a los módulos.")
elif st.session_state.user_perm not in ['Supervisor', 'Administrador']:
    st.error("No tienes permiso para acceder al Módulo de Supervisión/Presupuesto.")
else:
    st.title("💰 Módulo 3: Supervisión y Presupuesto")
    st.caption("Revisar diagnóstico y generar el costo final para el cliente.")
    
    # 1. Selección de OS Pendiente de Presupuesto
    pending_budgets_df = get_pending_budgets()
    
    if pending_budgets_df.empty:
        st.info("🎉 No hay Órdenes de Servicio pendientes de generar presupuesto.")
    else:
        # Crea una lista de opciones para el selectbox
        os_options = pending_budgets_df.apply(lambda row: f"OS N° {row['os_id']} - {row['placa']} ({row['cliente']})", axis=1).tolist()
        
        selected_option = st.selectbox(
            "Selecciona una Orden de Servicio para presupuestar:",
            options=['Selecciona una OS...'] + os_options,
            key="os_select_budget"
        )
        
        if selected_option != 'Selecciona una OS...':
            # Extraer el ID de la OS
            selected_os_id = int(selected_option.split(' ')[2])
            
            # Obtener detalles de la OS
            os_details = get_os_details_for_budget(selected_os_id)
            
            if os_details:
                st.markdown("---")
                st.subheader(f"Generando Presupuesto para OS N° {selected_os_id}")
                
                # --- Sección de Revisión de Diagnóstico (Módulo 2) ---
                with st.expander("🔬 Revisión del Diagnóstico Técnico", expanded=True):
                    col1, col2 = st.columns(2)
                    col1.metric("Vehículo", f"{os_details['vehiculo_marca']} {os_details['vehiculo_modelo']}")
                    col2.metric("Placa", os_details['vehiculo_placa'])
                    
                    st.markdown("**Diagnóstico del Mecánico (Causa Raíz):**")
                    st.info(os_details['diagnostico_mecanico'] or "N/A")
                    
                    st.markdown("**Pasos de Reparación Propuestos:**")
                    st.warning(os_details['pasos_reparacion_propuestos'] or "N/A")


                # --- Formulario de Presupuesto del Supervisor (Módulo 3) ---
                with st.form(key='budget_form'):
                    st.header("💵 Detalle de Costos")
                    
                    # 1. Recambios y Piezas
                    recambios = st.text_area(
                        "1. Lista detallada de Recambios/Piezas (para la cotización)",
                        height=100,
                        placeholder="Ej: Rótula superior izquierda (Marca X) - 1 und.\nFiltro de aceite - 1 und."
                    )
                    
                    # 2. Costo de Mano de Obra
                    col_mo, col_final = st.columns(2)
                    costo_mo = col_mo.number_input(
                        "2. Costo de Mano de Obra (sin IVA/impuestos)", 
                        min_value=0.0, step=0.01, format="%.2f", key="costo_mo_input"
                    )
                    
                    # 3. Presupuesto Final al Cliente
                    st.markdown("---")
                    st.subheader("Total a Cargar al Cliente")
                    
                    presupuesto_final = st.number_input(
                        "3. Presupuesto FINAL al Cliente (incluyendo IVA/impuestos, repuestos y MO)", 
                        min_value=0.0, step=0.01, format="%.2f", key="final_budget_input"
                    )
                    
                    st.markdown(f"**Recomendación:** Asegúrese de que el monto final es el que se le presentará al cliente. Actual OS Estado: **{os_details['estado']}**.")

                    submitted = st.form_submit_button("✅ GUARDAR PRESUPUESTO Y ENVIAR A APROBACIÓN", type="primary", use_container_width=True)

                    if submitted:
                        if recambios and presupuesto_final > 0:
                            if update_os_with_budget(selected_os_id, recambios, costo_mo, presupuesto_final):
                                st.success(f"🎉 Presupuesto de OS N° {selected_os_id} guardado. Enviado a **Aprobación del Cliente**.")
                                st.rerun()
                            else:
                                st.error("Ocurrió un error al guardar el presupuesto.")
                        else:
                            st.warning("🚨 Por favor, complete la lista de recambios y defina un monto de presupuesto final mayor a 0.")
