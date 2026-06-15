import streamlit as st
import os
import subprocess
import tempfile
import zipfile
import io
import ocrmypdf  # Ajout de l'import natif
from pathlib import Path
from datetime import datetime

# ── Configuration de la page Web ──────────────────────────────────────────────
st.set_page_config(page_title="Scanner OCR Universel", page_icon="⚙️", layout="wide")

# ── Exécutables (Serveur Cloud) ───────────────────────────────────────────────
TESSERACT_EXE = "tesseract"
LOG_FILE      = Path("ocr_log.txt")

# ── Extensions supportées ─────────────────────────────────────────────────────
PDF_EXTENSIONS   = {".pdf"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}

# ── Fonctions métier ──────────────────────────────────────────────────────────
def log(message: str) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(message + "\n")

def process_pdf(source_file: Path, dest_dir: Path) -> Path:
    dest_file = dest_dir / source_file.name
    ocrmypdf.ocr(
        source_file,       
        dest_file,         
        deskew=True,
        rotate_pages=True,
        force_ocr=True,    # On force l'OCR partout, même s'il y a déjà du texte raté
        language="fra",    # On indique explicitement que c'est du français
        jobs=4
    )
    log(f"[OK][PDF] {source_file.name} traité.")
    return dest_file

def process_image(source_file: Path, dest_dir: Path) -> Path:
    output_base = str(dest_dir / source_file.stem)
    subprocess.run(
        # On ajoute "-l", "fra" pour forcer Tesseract en français
        [TESSERACT_EXE, "-l", "fra", str(source_file), output_base, "pdf"],
        check=True,
    )
    dest_file = Path(output_base + ".pdf")
    log(f"[OK][IMG] {source_file.name} traité.")
    return dest_file

# ── Interface Utilisateur Streamlit ───────────────────────────────────────────
st.title("⚙️ OCRisation de documents")
st.write("Glissez-déposez vos fichiers (PDF ou images) ci-dessous. Le système les traitera et vous proposera de télécharger les résultats.")

st.divider()

# 1. Zone de Glisser-Déposer
toutes_extensions = list(PDF_EXTENSIONS | IMAGE_EXTENSIONS)
uploaded_files = st.file_uploader(
    "📁 Chargez vos documents ici", 
    type=[ext.replace('.', '') for ext in toutes_extensions], 
    accept_multiple_files=True
)

# 2. Bouton et traitement
if uploaded_files:
    if st.button("🚀 Lancer l'OCR sur ces fichiers", use_container_width=True):
        
        with tempfile.TemporaryDirectory() as temp_input_dir, tempfile.TemporaryDirectory() as temp_output_dir:
            input_dir = Path(temp_input_dir)
            output_dir = Path(temp_output_dir)
            
            fichiers_traites = []
            
            log(f"===== Début session OCR ({len(uploaded_files)} fichiers) : {datetime.now()} =====")
            
            progress_bar = st.progress(0)
            status_text = st.empty()

            for index, uploaded_file in enumerate(uploaded_files):
                status_text.text(f"Traitement en cours : {uploaded_file.name}...")
                
                source_file = input_dir / uploaded_file.name
                with open(source_file, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                extension = source_file.suffix.lower()
                
                try:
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
                
                progress_bar.progress((index + 1) / len(uploaded_files))
            
            status_text.text("Préparation de votre archive de téléchargement...")
            log(f"===== Fin session OCR : {datetime.now()} =====")
            
            # 3. Création du fichier ZIP final
            if fichiers_traites:
                zip_buffer = io.BytesIO()
                with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
                    for file_path in fichiers_traites:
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

with st.expander("📄 Voir le journal d'exécution (Logs)"):
    if LOG_FILE.exists():
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            st.text_area("Derniers logs :", value=f.read(), height=300)
    else:
        st.write("Aucun log pour le moment.")
