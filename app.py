"""Application web : découpage MP4 et transcription de petites séquences."""
import os
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime
from io import BytesIO
from pathlib import Path

import streamlit as st
from docx import Document

st.set_page_config(page_title='MP4 : découpage et transcription', page_icon='🎙️')
st.title('🎙️ MP4 : découpage et transcription')
st.caption('Deux outils indépendants. Le découpage ne charge pas Whisper.')

def save_upload(upload, folder):
    path = os.path.join(folder, 'source.mp4')
    with open(path, 'wb') as out:
        while chunk := upload.read(1024 * 1024):
            out.write(chunk)
    return path

def word_file(name, text):
    doc = Document()
    doc.add_heading('Transcription : ' + name, 0)
    doc.add_paragraph('Généré le ' + datetime.now().strftime('%d/%m/%Y %H:%M'))
    for line in text.splitlines():
        if line.strip(): doc.add_paragraph(line)
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()

split_tab, transcribe_tab = st.tabs(['✂️ Découper un MP4', '📝 Transcrire une séquence'])

with split_tab:
    st.write('Découpe un MP4 en séquences de 5 minutes, puis télécharge un ZIP.')
    source = st.file_uploader('Vidéo à découper', type=['mp4'], key='split_upload')
    if st.button('Découper en séquences de 5 minutes', disabled=source is None):
        if source.size > 200 * 1024 * 1024:
            st.error('Fichier trop volumineux pour cette version (200 Mo maximum).')
        elif shutil.which('ffmpeg') is None:
            st.error('FFmpeg est absent du serveur. Ajoute un fichier packages.txt contenant : ffmpeg')
        else:
            try:
                with st.spinner('Découpage en cours...'):
                    with tempfile.TemporaryDirectory() as work:
                        src = save_upload(source, work)
                        output_pattern = os.path.join(work, 'sequence_%03d.mp4')
                        command = ['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-i', src,
                                   '-map', '0:a:0', '-vn', '-c:a', 'aac', '-b:a', '48k',
                                   '-f', 'segment', '-segment_time', '300', '-reset_timestamps', '1', output_pattern]
                        proc = subprocess.run(command, capture_output=True, text=True, timeout=900)
                        if proc.returncode != 0:
                            raise RuntimeError(proc.stderr[-1500:] or 'Erreur FFmpeg')
                        parts = sorted(Path(work).glob('sequence_*.mp4'))
                        if not parts: raise RuntimeError('Aucune séquence créée. Vérifie que le MP4 contient une piste audio.')
                        zip_buffer = BytesIO()
                        with zipfile.ZipFile(zip_buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                            for part in parts: archive.write(part, arcname=part.name)
                        st.session_state['split_zip'] = zip_buffer.getvalue()
                        st.session_state['split_name'] = Path(source.name).stem + '_sequences_5min.zip'
                        st.session_state['split_count'] = len(parts)
                st.success(f"Découpage terminé : {st.session_state['split_count']} séquences audio MP4.")
            except subprocess.TimeoutExpired:
                st.error('Le découpage a dépassé le délai de 15 minutes. Un serveur plus puissant est nécessaire.')
            except Exception as exc:
                st.error(f'Échec du découpage ({type(exc).__name__}) : {exc}')
    if 'split_zip' in st.session_state:
        st.download_button('📦 Télécharger les séquences ZIP', st.session_state['split_zip'],
                           file_name=st.session_state['split_name'], mime='application/zip')
        st.caption('Le ZIP est temporairement conservé dans cette session. Télécharge-le avant de fermer la page.')

with transcribe_tab:
    st.write('Importe une séquence MP4 de 5 minutes pour la transcrire.')
    clip = st.file_uploader('Séquence MP4', type=['mp4'], key='transcribe_upload')
    model_name = st.selectbox('Modèle Whisper', ['tiny', 'base'], index=0)
    if st.button('Transcrire cette séquence', disabled=clip is None):
        try:
            if clip.size > 200 * 1024 * 1024:
                st.error('Fichier trop volumineux.')
            else:
                with tempfile.TemporaryDirectory() as work:
                    path = save_upload(clip, work)
                    with st.spinner('Chargement de Whisper...'):
                        from faster_whisper import WhisperModel
                        model = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=2, num_workers=1)
                    with st.spinner('Transcription en cours...'):
                        segments, _ = model.transcribe(path, language='fr', beam_size=1, vad_filter=True)
                        lines = []
                        for seg in segments:
                            seconds = int(seg.start)
                            lines.append(f'[{seconds//60:02d}:{seconds%60:02d}] {seg.text.strip()}')
                        text = '\n'.join(lines)
                if text:
                    st.success('Transcription terminée.')
                    st.text_area('Texte', text, height=250)
                    name = Path(clip.name).stem
                    st.download_button('Télécharger TXT', text.encode('utf-8'), file_name=name+'.txt')
                    st.download_button('Télécharger Word', word_file(name, text), file_name=name+'.docx',
                                       mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                else: st.warning('Aucune parole détectée.')
        except Exception as exc:
            st.error(f'Échec de la transcription ({type(exc).__name__}) : {exc}')

st.info('Les séquences sont audio uniquement, encapsulées en MP4 pour être compatibles avec la transcription. Une panne du serveur peut interrompre le traitement : sauvegarde les résultats au fur et à mesure.')
