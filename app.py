"""Application Streamlit de transcription légère, sans modèle chargé au démarrage."""
import os
import tempfile
from datetime import datetime
from io import BytesIO
from pathlib import Path

import streamlit as st
from docx import Document

st.set_page_config(page_title='Transcription MP4', page_icon='🎙️')
st.title('🎙️ Transcription de vidéo MP4')
st.success('Application démarrée. Le modèle de transcription ne se charge que lorsque vous lancez le traitement.')
st.caption('Version de diagnostic allégée : transcription en français et export Word. Pas encore de résumé IA.')

upload = st.file_uploader('Choisir un fichier MP4 (maximum 200 Mo sur cet hébergement)', type=['mp4'])
model_name = st.selectbox('Modèle de transcription', ['tiny', 'base'], index=0)
st.warning('Pour un premier essai, utilisez une vidéo de 2 à 5 minutes. Une vidéo de 1 à 2 heures peut dépasser les ressources gratuites.')

def word_file(title, text):
    doc = Document()
    doc.add_heading('Transcription : ' + title, 0)
    doc.add_paragraph('Généré le ' + datetime.now().strftime('%d/%m/%Y %H:%M'))
    for line in text.splitlines():
        if line.strip():
            doc.add_paragraph(line)
    output = BytesIO()
    doc.save(output)
    return output.getvalue()

if st.button('Transcrire la vidéo', type='primary', disabled=upload is None):
    path = None
    try:
        if upload.size > 200 * 1024 * 1024:
            st.error('Fichier trop volumineux : maximum 200 Mo.')
            st.stop()
        with st.spinner('Copie temporaire de la vidéo...'):
            with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp:
                path = temp.name
                while True:
                    block = upload.read(1024 * 1024)
                    if not block:
                        break
                    temp.write(block)
        with st.spinner('Chargement du modèle Whisper. Le premier essai peut nécessiter un téléchargement...'):
            from faster_whisper import WhisperModel
            model = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=2, num_workers=1)
        with st.spinner('Transcription en cours...'):
            segments, _ = model.transcribe(path, language='fr', beam_size=1, vad_filter=True)
            lines = []
            for segment in segments:
                t = int(segment.start)
                lines.append(f'[{t//3600:02d}:{t//60%60:02d}:{t%60:02d}] {segment.text.strip()}')
            text = '\n'.join(lines)
        if not text.strip():
            st.warning('Aucune parole détectée dans cette vidéo.')
        else:
            st.success('Transcription terminée !')
            st.text_area('Texte transcrit', text, height=300)
            stem = Path(upload.name).stem
            st.download_button('Télécharger la transcription TXT', text.encode('utf-8'), file_name=stem+'_transcription.txt')
            st.download_button('Télécharger la transcription Word', word_file(stem, text), file_name=stem+'_transcription.docx', mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
    except MemoryError:
        st.error('Mémoire insuffisante. Essayez une vidéo plus courte ou un serveur plus puissant.')
    except Exception as exc:
        st.error(f'Échec du traitement ({type(exc).__name__}) : {exc}')
        st.info('Si la page entière affiche « Oh no », consultez les journaux Streamlit : le processus a peut-être été arrêté par le serveur.')
    finally:
        if path and os.path.exists(path):
            os.remove(path)
