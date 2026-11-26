import io
from typing import List, Dict, Any, Tuple
import pypdf

def extract_pdf_content(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """
    Extrae texto y metadatos de un archivo PDF en memoria.
    Retorna un diccionario con páginas, conteo de palabras y estado.
    """
    reader = pypdf.PdfReader(io.BytesIO(file_bytes))
    num_pages = len(reader.pages)
    pages_data = []
    total_words = 0
    has_text = False

    for idx, page in enumerate(reader.pages):
        page_num = idx + 1
        text = page.extract_text() or ""
        text = text.strip()
        word_count = len(text.split()) if text else 0
        total_words += word_count
        if text:
            has_text = True
        
        pages_data.append({
            "page_num": page_num,
            "text": text,
            "word_count": word_count
        })

    return {
        "filename": filename,
        "num_pages": num_pages,
        "total_words": total_words,
        "pages": pages_data,
        "has_text": has_text,
        "file_bytes": file_bytes,
    }

def format_context_for_prompt(documents: List[Dict[str, Any]], max_chars_per_doc: int = 150000) -> str:
    """
    Formatea el contenido de los documentos para inyectarlo en el prompt del sistema.
    Incluye delimitadores claros por archivo y número de página.
    """
    context_blocks = []
    for doc in documents:
        doc_header = f"========================================\nDOCUMENTO: {doc['filename']} (Total páginas: {doc['num_pages']})\n========================================"
        page_blocks = []
        doc_char_count = 0
        for page in doc["pages"]:
            if page["text"]:
                block = f"\n--- [Archivo: {doc['filename']} | Página {page['page_num']}] ---\n{page['text']}\n"
                doc_char_count += len(block)
                if doc_char_count > max_chars_per_doc:
                    page_blocks.append(f"\n[... Contenido truncado por límite de tamaño en {doc['filename']} ...]\n")
                    break
                page_blocks.append(block)
        
        if not page_blocks:
            page_blocks.append("\n(Aviso: No se detectó texto seleccionable en este documento; podría ser una imagen escaneada).\n")
        
        context_blocks.append(doc_header + "\n" + "".join(page_blocks))

    return "\n\n".join(context_blocks)
