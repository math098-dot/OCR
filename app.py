import streamlit as st
import os
import subprocess
import tempfile
import zipfile
import io
from pathlib import Path
from datetime import datetime

# ── Configuration de la page Web ──────────────────────────────────────────────
st.set_page_config(page_title="Scanner OCR Universel", page_icon="⚙️", layout="wide")

# ── Exécutables (Ton environnement local) ─────────────────────────────────────
PYTHON_EXE    = r"C:\Users\mathis\AppData\Local\Python\pythoncore-3.14-64\python.exe"
TESSERACT_EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
LOG_FILE      = Path(r"C:\Docs_OCR\ocr_log.txt") 

# ── Extensions supportées ─────────────────────────────────────────────────────
PDF_EXTENSIONS   = {".pdf"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}

# ── Fonctions métier ──────────────────────────────────────────────────────────
def log(message: str) -> None:
    # Créer le dossier parent du log s'il n'existe pas
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(message + "\n")

def process_pdf(source_file: Path, dest_dir: Path) -> Path:
    dest_file = dest_dir / source_file.name
    subprocess.run(
        [
            PYTHON_EXE, "-m", "ocrmypdf",
            "-j", "6",
            "--skip-text",
            "--rotate-pages",
            "--deskew",
            str(source_file),
            str(dest_file),
        ],
        check=True,
    )
    log(f"[OK][PDF] {source_file.name} traité.")
    return dest_file

def process_image(source_file: Path, dest_dir: Path) -> Path:
    output_base = str(dest_dir / source_file.stem)
    subprocess.run(
        [TESSERACT_EXE, str(source_file), output_base, "pdf"],
        check=True,
    )
    dest_file = Path(output_base + ".pdf")
    log(f"[OK][IMG] {source_file.name} traité.")
    return dest_file

# ── Interface Utilisateur Streamlit ───────────────────────────────────────────
st.title("⚙️ OCRisation de documents")
st.write("Glissez-déposez vos fichiers (PDF ou images) ci-dessous. Le système les traitera et vous proposera de télécharger les résultats.")

st.divider()

# 1. Zone de Glisser-Déposer (Accepte plusieurs fichiers)
toutes_extensions = list(PDF_EXTENSIONS | IMAGE_EXTENSIONS)
uploaded_files = st.file_uploader(
    "📁 Chargez vos documents ici", 
    type=[ext.replace('.', '') for ext in toutes_extensions], 
    accept_multiple_files=True
)

# 2. Bouton et traitement
if uploaded_files:
    if st.button("🚀 Lancer l'OCR sur ces fichiers", use_container_width=True):
        
        # On crée des dossiers temporaires pour isoler ce traitement
        with tempfile.TemporaryDirectory() as temp_input_dir, tempfile.TemporaryDirectory() as temp_output_dir:
            input_dir = Path(temp_input_dir)
            output_dir = Path(temp_output_dir)
            
            fichiers_traites = []
            
            log(f"===== Début session OCR ({len(uploaded_files)} fichiers) : {datetime.now()} =====")
            
            # Barre de progression visuelle pour l'utilisateur
            progress_bar = st.progress(0)
            status_text = st.empty()

            for index, uploaded_file in enumerate(uploaded_files):
                status_text.text(f"Traitement en cours : {uploaded_file.name}...")
                
                # Sauvegarde du fichier uploadé dans le dossier temporaire d'entrée
                source_file = input_dir / uploaded_file.name
                with open(source_file, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                extension = source_file.suffix.lower()
                
                try:
                    # Routage selon l'extension
                    if extension in PDF_EXTENSIONS:
                        result_path = process_pdf(source_file, output_dir)
                        fichiers_traites.append(result_path)
                    elif extension in IMAGE_EXTENSIONS:
                        result_path = process_image(source_file, output_dir)
                        fichiers_traites.append(result_path)
                    else:
                        log(f"[SKIP] {source_file.name} (extension non supportée)")
                except Exception as e:
                    st.error(f"Erreur sur le fichier {uploaded_file.name} : {e}")
                    log(f"[ERROR] {source_file.name} :: {e}")
                
                # Mise à jour de la barre de progression
                progress_bar.progress((index + 1) / len(uploaded_files))
            
            status_text.text("Préparation de votre archive de téléchargement...")
            log(f"===== Fin session OCR : {datetime.now()} =====")
            
            # 3. Création du fichier ZIP final en mémoire
            if fichiers_traites:
                zip_buffer = io.BytesIO()
                with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
                    for file_path in fichiers_traites:
                        # Ajoute le fichier au zip avec son nom d'origine (+_OCR)
                        zip_file.write(file_path, arcname=f"OCR_{file_path.name}")
                
                zip_buffer.seek(0)
                
                st.success("✅ Tous les documents ont été traités avec succès !")
                
                # 4. Bouton de téléchargement
                st.download_button(
                    label="📥 Télécharger les documents OCRisés (.zip)",
                    data=zip_buffer,
                    file_name=f"Documents_OCR_{datetime.now().strftime('%Y%m%d_%H%M')}.zip",
                    mime="application/zip",
                    use_container_width=True
                )
            else:
                st.warning("Aucun fichier n'a pu être traité.")

st.divider()

# Affichage des logs interactif (Optionnel, tu peux l'enlever si tu veux épurer l'interface)
with st.expander("📄 Voir le journal d'exécution (Logs)"):
    if LOG_FILE.exists():
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            st.text_area("Derniers logs :", value=f.read(), height=300)
    else:
        st.write("Aucun log pour le moment.")