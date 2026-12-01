"""Datos pendientes y acceso al formulario único de edición de fichas."""
import streamlit as st
from app import datos_pendientes


def mensaje_guardado():
    mensaje=st.session_state.pop('calidad_guardado',None)
    if mensaje:st.success(mensaje)


def mostrar(proveedor,motor,lectura,pagina_edicion=None):
    st.title('Calidad de fichas')
    st.write('La fecha de nacimiento es prioritaria para estudiar la evolución por edad y comparar trayectorias.')
    st.caption('Completa los datos confirmados por los clubes o federaciones. El DNI puede seguir pendiente sin impedir el seguimiento.')
    mensaje_guardado()
    datos_pendientes.mostrar(proveedor,motor,lectura,priorizar_nacimiento=True,permitir_edicion=True,pagina_edicion=pagina_edicion)
    from app import duplicados
    duplicados.mostrar(proveedor,motor,lectura)
