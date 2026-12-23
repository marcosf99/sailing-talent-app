"""Presentación compartida de motivos, límites y siguiente comprobación."""
import streamlit as st
from services.progresion import explicar_seguimiento


def mostrar(persona,fecha,*,explicacion=None,acciones=True):
    e=explicacion if explicacion is not None else explicar_seguimiento(persona,fecha)
    st.markdown('**'+e['etiqueta']+'**')
    for motivo in e['motivos']:st.caption(motivo)
    with st.expander('Por qué observar y qué comprobar'):
        st.markdown('**Contexto y límites**')
        for limite in e['limites']:st.caption(limite)
        if acciones:
            st.markdown('**Próximas comprobaciones sugeridas**')
            if e['acciones']:
                for accion in e['acciones']:st.write('• '+accion)
            else:st.caption('Revisar el contexto con el técnico y acordar la próxima observación.')
            st.caption('Son sugerencias; el responsable decide y guarda las acciones del seguimiento.')
    return e
