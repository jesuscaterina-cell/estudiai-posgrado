import os
import streamlit as st
from dotenv import load_dotenv

# Cargar variables de entorno desde .env si existe
load_dotenv()

from pdf_utils import extract_pdf_content, format_context_for_prompt
from gemini_service import (
    STUDY_MODES,
    ACADEMIC_LEVELS,
    get_client,
    build_system_instruction,
    stream_chat_response,
)

# Configuración de página
st.set_page_config(
    page_title="EstudiAI - Tu Asistente de Posgrado y Exámenes",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estilos CSS personalizados para mejorar el diseño
st.markdown(
    """
    <style>
    .main-title {
        font-size: 2.3rem;
        font-weight: 800;
        background: linear-gradient(90deg, #0d47a1 0%, #1976d2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    .sub-title {
        color: #4b5563;
        font-size: 1.05rem;
        margin-bottom: 1.2rem;
    }
    .posgrado-badge {
        display: inline-block;
        padding: 5px 12px;
        border-radius: 16px;
        font-size: 0.85rem;
        font-weight: 700;
        background: linear-gradient(135deg, #e0f2fe 0%, #bae6fd 100%);
        color: #0369a1;
        border: 1px solid #7dd3fc;
        margin-bottom: 12px;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 8px 16px;
        border-radius: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Inicialización de variables en Session State
if "messages" not in st.session_state:
    st.session_state.messages = []

if "processed_docs" not in st.session_state:
    st.session_state.processed_docs = {}

if "api_key" not in st.session_state:
    st.session_state.api_key = os.getenv("GEMINI_API_KEY", "")

# -------------------------------------------------------------
# SIDEBAR: CONFIGURACIÓN Y DOCUMENTOS
# -------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🎓 **EstudiAI — Posgrado**")
    st.caption("Preparación de exámenes de alto nivel con validación de fuentes.")
    st.divider()

    # 1. Configuración de API Key
    st.markdown("### 🔑 **1. Configuración Gemini**")
    api_key_input = st.text_input(
        "Gemini API Key",
        value=st.session_state.api_key,
        type="password",
        help="Obtén tu clave gratuita en https://aistudio.google.com/app/apikey",
        placeholder="AIzaSy...",
    )
    if api_key_input != st.session_state.api_key:
        st.session_state.api_key = api_key_input

    if st.session_state.api_key:
        st.success("API Key cargada y activa.", icon="✅")
    else:
        st.warning("Ingresa tu API Key para poder chatear.", icon="⚠️")

    # Selección de modelo
    model_choice = st.selectbox(
        "Modelo de IA",
        options=[
            "gemini-3.5-flash",
            "gemini-3.5-flash-lite",
            "gemini-3-flash-preview",
            "gemini-3.8-flash",
        ],
        index=0,
        help="Gemini 3.5 Flash es el modelo recomendado: ultra rápido, inteligente y estable.",
    )

    st.divider()

    # 2. Nivel Académico y Modo
    st.markdown("### 🏛️ **2. Nivel y Dinámica**")
    academic_level = st.selectbox(
        "Nivel Académico",
        options=list(ACADEMIC_LEVELS.keys()),
        index=0,
        help="Define la severidad, exigencia y profundidad de las devoluciones de la IA.",
    )

    selected_mode = st.selectbox(
        "Modo de interacción",
        options=list(STUDY_MODES.keys()),
        index=0,
    )
    mode_data = STUDY_MODES[selected_mode]
    st.info(f"{mode_data['icon']} **{selected_mode}**\n\n{mode_data['description']}")

    st.divider()

    # 3. Carga de Documentos PDF
    st.markdown("### 📂 **3. Subir Material (PDF)**")
    uploaded_files = st.file_uploader(
        "Exámenes anteriores, resúmenes, apuntes:",
        type=["pdf"],
        accept_multiple_files=True,
        help="Sube los PDFs que usarás como fuente exclusiva de verdad para tus respuestas.",
    )

    # Procesar archivos subidos
    current_filenames = {f.name for f in uploaded_files} if uploaded_files else set()
    
    # Eliminar de la memoria archivos que el usuario deseleccionó
    to_remove = [name for name in st.session_state.processed_docs if name not in current_filenames]
    for name in to_remove:
        del st.session_state.processed_docs[name]

    # Extraer texto de nuevos archivos
    if uploaded_files:
        for uploaded_file in uploaded_files:
            if uploaded_file.name not in st.session_state.processed_docs:
                with st.spinner(f"Procesando {uploaded_file.name}..."):
                    file_bytes = uploaded_file.read()
                    doc_data = extract_pdf_content(file_bytes, uploaded_file.name)
                    st.session_state.processed_docs[uploaded_file.name] = doc_data

    # Métricas de documentos
    docs_list = list(st.session_state.processed_docs.values())
    total_docs = len(docs_list)
    total_pages = sum(d["num_pages"] for d in docs_list)
    total_words = sum(d["total_words"] for d in docs_list)

    if total_docs > 0:
        st.markdown(f"**📚 {total_docs} Documentos cargados:**")
        col_m1, col_m2 = st.columns(2)
        with col_m1:
            st.metric("Páginas", total_pages)
        with col_m2:
            st.metric("Palabras", f"{total_words:,}")

        # Listado de documentos cargados
        with st.expander("Ver lista de archivos cargados"):
            for doc in docs_list:
                status_icon = "📄" if doc["has_text"] else "⚠️"
                st.write(f"{status_icon} **{doc['filename']}** ({doc['num_pages']} págs, {doc['total_words']:,} palabras)")
                if not doc["has_text"]:
                    st.caption("*(No se detectó texto extraíble en este archivo. Verifica si es escaneado)*")
    else:
        st.caption("Aún no has subido archivos PDF.")

    st.divider()

    # Controles de conversación
    if st.button("🗑️ Limpiar Conversación", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# -------------------------------------------------------------
# ÁREA PRINCIPAL
# -------------------------------------------------------------
st.markdown('<div class="main-title">🎓 EstudiAI — Preparador de Examen de Posgrado</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Entrena resolución de casos, simulacros de tribunal oral y defensa técnica basada en tus PDFs.</div>',
    unsafe_allow_html=True,
)

# Mensaje de bienvenida si no hay material cargado
if not docs_list:
    st.info(
        """
        ### 👋 ¡Bienvenido a tu Centro de Entrenamiento de Posgrado!
        Para comenzar la preparación:
        1. **Sube tus PDFs** en la barra lateral izquierda (exámenes de años anteriores, bibliografía obligatoria, resoluciones, casos o apuntes).
        2. Tus credenciales de **Gemini API** ya están activadas y configuradas.
        3. Apenas cargues los documentos, se habilitarán los simulacros de tribunal y análisis de casos.
        """,
        icon="📚",
    )
else:
    # Selector de acciones rápidas de estudio para posgrado
    st.markdown(
        f'<div class="posgrado-badge">Nivel Activo: {academic_level.split("(")[0].strip()} | {total_docs} documentos listos</div>',
        unsafe_allow_html=True,
    )

    tab_posgrado, tab_analisis = st.tabs([
        "🏛️ Simulador de Posgrado & Tribunal",
        "📊 Radiografía & Repaso Estratégico",
    ])

    quick_prompt = None

    with tab_posgrado:
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("🏛️ Simular Pregunta de Tribunal", use_container_width=True, help="La IA hace una pregunta compleja y exigente con repregunta."):
                quick_prompt = "Actúa como presidente de un tribunal examinador de posgrado. Examíname con UNA SOLA pregunta rigurosa basada en mis PDFs (un caso, dilema o desafío analítico). Espera mi respuesta para evaluarme con la rúbrica y formularme la repregunta oral."
        with col2:
            if st.button("💼 Plantear Caso Práctico Real", use_container_width=True, help="Presenta un problema profesional real derivado de los apuntes."):
                quick_prompt = "Plantea un caso de estudio profesional complejo basado en mis PDFs con datos, restricciones y un dilema real. Pídeme que diagnostique el problema y formule la solución fundamentada en los apuntes."
        with col3:
            if st.button("⏱️ Simulacro de Examen (3 Consignas)", use_container_width=True, help="Examen completo de 3 partes con rúbrica."):
                quick_prompt = "Diseña un simulacro de examen completo de posgrado de 3 preguntas (1: análisis conceptual profundo, 2: resolución de caso práctico, 3: pregunta basada en los exámenes viejos). Preséntame la estructura y dame la primera consigna para comenzar a responder."

    with tab_analisis:
        col4, col5, col6 = st.columns(3)
        with col4:
            if st.button("📊 Radiografía de Exámenes Viejos", use_container_width=True, help="Detecta los temas infaltables y estilos de los profesores."):
                quick_prompt = "Realiza un análisis forense de los exámenes anteriores y apuntes cargados: ¿Cuáles son los temas infaltables que siempre toman, qué estilo de preguntas hacen los profesores y cuáles son las trampas o penalizaciones más comunes?"
        with col5:
            if st.button("🔍 Detectar Preguntas Trampa", use_container_width=True, help="Prueba tus puntos ciegos más comunes."):
                quick_prompt = "¿Cuáles son los 3 conceptos o distinciones más fáciles de confundir en este material según los exámenes cargados? Hazme una pregunta trampa para ver si caigo en el error o si domino la diferencia."
        with col6:
            if st.button("📋 Resumir Ejes Temáticos Clave", use_container_width=True, help="Síntesis de los núcleos conceptuales indispensables."):
                quick_prompt = "Elabora una síntesis ejecutiva de los 5 núcleos temáticos indispensables de todos los documentos cargados, citando las páginas clave para repasar."

    if quick_prompt:
        st.session_state.messages.append({"role": "user", "content": quick_prompt})
        st.rerun()

# Mostrar historial de mensajes
for msg in st.session_state.messages:
    role = msg["role"]
    avatar = "🧑‍🎓" if role == "user" else "🏛️"
    with st.chat_message(role, avatar=avatar):
        st.markdown(msg["content"])

# Entrada de chat
user_input = st.chat_input("Escribe tu respuesta al tribunal, consulta o análisis del caso...")

if user_input:
    # Agregar mensaje del usuario al chat
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(user_input)

# Generar respuesta de la IA si el último mensaje es del usuario
if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    if not st.session_state.api_key:
        st.error("⚠️ Por favor ingresa tu API Key de Gemini en la barra lateral para continuar.")
    else:
        with st.chat_message("assistant", avatar="🏛️"):
            response_placeholder = st.empty()
            full_response = ""

            try:
                # 1. Preparar cliente
                client = get_client(st.session_state.api_key)

                # 2. Preparar contexto de PDFs
                docs_context = format_context_for_prompt(docs_list)

                # 3. Construir instrucción de sistema con nivel académico y modo
                system_instruction = build_system_instruction(
                    mode_name=selected_mode,
                    documents_context=docs_context,
                    academic_level=academic_level,
                )

                # 4. Llamar a la API con streaming
                with st.spinner("El Tribunal está analizando tus documentos y evaluando..."):
                    stream = stream_chat_response(
                        client=client,
                        model_name=model_choice,
                        system_instruction=system_instruction,
                        messages_history=st.session_state.messages,
                    )

                    for chunk in stream:
                        full_response += chunk
                        response_placeholder.markdown(full_response + "▌")

                response_placeholder.markdown(full_response)
                st.session_state.messages.append({"role": "assistant", "content": full_response})

            except Exception as e:
                error_msg = f"❌ Ocurrió un error al consultar a Gemini: {str(e)}"
                response_placeholder.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
