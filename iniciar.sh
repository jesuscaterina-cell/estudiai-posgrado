#!/bin/bash
# Script de inicio rápido para EstudiAI

cd "$(dirname "$0")"

echo "=========================================="
echo " 🎓 Iniciando EstudiAI..."
echo "=========================================="

if [ ! -d "venv" ]; then
    echo "Creando entorno virtual..."
    python3 -m venv venv
    venv/bin/pip install -r requirements.txt
fi

echo "Levantando el servidor de Streamlit..."
./venv/bin/streamlit run app.py
