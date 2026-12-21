"""Découpage MP4 et transcription progressive d'un ZIP de séquences."""
import os
import shutil
import subprocess
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path
import streamlit as st
from docx import Document

st.set_page_config(page_title='MP4 découpage et transcription', page_icon='🎙️')
st.title('🎙️ MP4 : découpage et transcription')
st.caption('Découpage en 5 minutes, transcription progressive et export Word.')

def write_upload(upload, path):
    with open(path, 'wb') as f:
        while chunk := upload.read(1024 * 1024):
            f.write(chunk)

def word_bytes(text):
    doc = Document()
    doc.add_heading('Transcription de réunion', 0)
    for line in text.splitlines():
        if line.startswith('### '): doc.add_heading(line[4:], level=2)
        elif line.strip(): doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()

def transcribe(path):
    from faster_whisper import WhisperModel
    model = WhisperModel('tiny', device='cpu', compute_type='int8', cpu_threads=2, num_workers=1)
    segments, _ = model.transcribe(path, language='fr', beam_size=1, vad_filter=True)
    return '\n'.join(s.text.strip() for s in segments) or '[Aucune parole détectée]'

def downloads(text, prefix):
    st.download_button('💾 Télécharger TXT', text.encode('utf-8'), file_name=prefix+'.txt', mime='text/plain')
    st.download_button('📄 Télécharger Word', word_bytes(text), file_name=prefix+'.docx', mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document')

t1,t2,t3=st.tabs(['✂️ Découper un MP4','📝 Transcrire une séquence','📦 Transcrire un ZIP'])
with t1:
    uploaded=st.file_uploader('Vidéo MP4',type=['mp4'],key='video')
    if st.button('Découper en séquences de 5 minutes',disabled=uploaded is None):
        if not shutil.which('ffmpeg'):
            st.error('FFmpeg absent : vérifie packages.txt (une ligne : ffmpeg), puis redéploie.')
        else:
            try:
                with st.spinner('Découpage en cours...'):
                    with tempfile.TemporaryDirectory() as d:
                        src=os.path.join(d,'source.mp4')
                        write_upload(uploaded,src)
                        cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-i',src,'-map','0:a:0','-vn','-c:a','aac','-b:a','48k','-f','segment','-segment_time','300','-reset_timestamps','1',os.path.join(d,'sequence_%03d.mp4')]
                        subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=900)
                        parts=sorted(Path(d).glob('sequence_*.mp4'))
                        if not parts: raise RuntimeError('Aucune piste audio détectée.')
                        output=BytesIO()
                        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
                            for p in parts: z.write(p,p.name)
                        st.session_state['split_result']=output.getvalue()
                        st.session_state['split_count']=len(parts)
                st.success(f"{st.session_state['split_count']} séquences créées.")
            except Exception as e: st.error(f'Découpage impossible : {e}')
    if 'split_result' in st.session_state:
        st.download_button('📦 Télécharger le ZIP',st.session_state['split_result'],file_name='sequences_5_minutes.zip',mime='application/zip')
with t2:
    clip=st.file_uploader('Une séquence MP4',type=['mp4'],key='clip')
    if st.button('Transcrire cette séquence',disabled=clip is None):
        try:
            with tempfile.TemporaryDirectory() as d:
                p=os.path.join(d,'clip.mp4');write_upload(clip,p)
                with st.spinner('Transcription en cours...'): text=transcribe(p)
            st.session_state['single_result']=text
            st.session_state['single_name']=Path(clip.name).stem
        except Exception as e: st.error(f'Erreur : {e}')
    if 'single_result' in st.session_state:
        st.text_area('Transcription',st.session_state['single_result'],height=200)
        downloads(st.session_state['single_result'],st.session_state['single_name'])
with t3:
    st.write('Importe ton ZIP de 13 séquences. Clique une fois par séquence pour éviter de surcharger le serveur.')
    uploaded_zip=st.file_uploader('ZIP des séquences',type=['zip'],key='zip')
    if uploaded_zip:
        import hashlib
        data=uploaded_zip.getvalue()
        digest=hashlib.sha256(data).hexdigest()
        if st.session_state.get('zip_digest')!=digest:
            st.session_state['zip_digest']=digest
            st.session_state['zip_results']={}
        try:
            with zipfile.ZipFile(BytesIO(data)) as z:
                names=sorted(n for n in z.namelist() if n.lower().endswith('.mp4') and not n.endswith('/'))
                if not names or len(names)>100:
                    st.error('Le ZIP doit contenir entre 1 et 100 fichiers MP4.')
                else:
                    results=st.session_state['zip_results']
                    pending=[n for n in names if n not in results]
                    st.write(f'**Progression : {len(results)} / {len(names)} séquences**')
                    if pending and st.button('▶️ Transcrire la prochaine séquence',type='primary'):
                        name=pending[0]
                        if z.getinfo(name).file_size>50*1024*1024:
                            st.error('Séquence trop volumineuse : maximum 50 Mo.')
                        else:
                            try:
                                with tempfile.TemporaryDirectory() as d:
                                    path=os.path.join(d,'segment.mp4')
                                    with z.open(name) as src,open(path,'wb') as dest: shutil.copyfileobj(src,dest)
                                    with st.spinner('Transcription de '+name+'...'):
                                        text=transcribe(path)
                                results[name]=text
                                st.success(name+' terminé. Sauvegarde le résultat avant de continuer.')
                            except Exception as e: st.error(f'Erreur sur {name} : {e}')
                    if results:
                        combined='\n\n'.join('### '+name+'\n'+results[name] for name in names if name in results)
                        downloads(combined,'transcription_progressive')
                    if not pending: st.success('Toutes les séquences ont été transcrites !')
        except zipfile.BadZipFile: st.error('ZIP invalide.')
    st.warning('La progression est conservée uniquement tant que la session Streamlit reste active. Télécharge le Word après chaque séquence : un redémarrage peut effacer la progression. La reprise automatique après une panne n’est pas encore disponible.')
