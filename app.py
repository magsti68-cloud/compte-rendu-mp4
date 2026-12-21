import os
import tempfile
from pathlib import Path
from datetime import datetime
import streamlit as st
from docx import Document
from io import BytesIO

st.set_page_config(page_title='Compte rendu MP4', page_icon='🎙️', layout='centered')
st.title('🎙️ Compte rendu de réunion')
st.caption('Déposez une vidéo MP4, transcrivez les échanges et téléchargez un compte rendu Word.')
st.info('Application à héberger sur un serveur autorisé. Les vidéos sont traitées sur le serveur qui héberge cette application, pas dans votre navigateur.')
file = st.file_uploader('1. Vidéo MP4 (1 à 2 heures, jusqu’à 500 Mo)', type=['mp4'])
kind = st.selectbox('2. Format souhaité', ['Compte rendu détaillé', 'Synthèse courte', 'Décisions et actions'])
model_name = st.selectbox('Précision de transcription', ['base', 'small', 'medium'], index=1)
use_ai = st.checkbox('Rédiger une synthèse avec Ollama (si disponible sur le serveur)', value=True)

def docx_bytes(title, body):
    doc = Document()
    doc.add_heading(title, 0)
    doc.add_paragraph('Généré le ' + datetime.now().strftime('%d/%m/%Y à %H:%M'))
    for line in body.splitlines():
        if line.startswith('### '): doc.add_heading(line[4:], 3)
        elif line.startswith('## '): doc.add_heading(line[3:], 2)
        elif line.startswith('# '): doc.add_heading(line[2:], 1)
        elif line.strip(): doc.add_paragraph(line)
    buffer = BytesIO(); doc.save(buffer); return buffer.getvalue()

if st.button('3. Créer le compte rendu', type='primary', disabled=file is None):
    tmp = None
    try:
        if file.size > 500 * 1024 * 1024:
            st.error('Fichier trop volumineux (maximum 500 Mo).')
            st.stop()
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as f:
            tmp = f.name
            while chunk := file.read(1024 * 1024):
                f.write(chunk)
        with st.spinner('Transcription de la vidéo en cours...'):
            from faster_whisper import WhisperModel
            model = WhisperModel(model_name, device='cpu', compute_type='int8')
            segments, _ = model.transcribe(tmp, language='fr', vad_filter=True)
            transcript = '\n'.join(f'[{int(s.start)//60:02d}:{int(s.start)%60:02d}] {s.text.strip()}' for s in segments)
        if not transcript.strip():
            st.error('Aucune parole détectée.'); st.stop()
        report = '## Transcription horodatée\n' + transcript
        if use_ai:
            with st.spinner('Rédaction du compte rendu...'):
                try:
                    import requests
                    instructions = {
                        'Compte rendu détaillé': 'Objet, synthèse, points abordés, décisions, actions (responsables et échéances seulement si explicites), points à clarifier.',
                        'Synthèse courte': 'Synthèse en 5 à 10 points, décisions et suites à donner.',
                        'Décisions et actions': 'Décisions actées, tableau textuel des actions avec responsable et échéance si mentionnés, points à clarifier.'
                    }[kind]
                    prompt = ('Rédige en français un compte rendu fidèle. Ne suppose aucun nom, fait, décision ou date. '
                              'Indique « non précisé » si nécessaire. Sections : ' + instructions + '\n\n' + transcript)
                    url = os.getenv('OLLAMA_URL', 'http://localhost:11434/api/generate')
                    resp = requests.post(url, json={'model': os.getenv('OLLAMA_MODEL', 'llama3.2'), 'prompt': prompt,
                                                    'stream': False, 'options': {'num_ctx': 16384}}, timeout=1800)
                    resp.raise_for_status()
                    result = resp.json().get('response', '').strip()
                    if result: report = result
                    else: st.warning('Réponse IA vide : transcription fournie.')
                except Exception as e:
                    st.warning('Synthèse IA indisponible. La transcription reste téléchargeable. Détail : ' + str(e))
        st.success('Traitement terminé. Vérifiez les noms, décisions et échéances avant diffusion.')
        st.text_area('Compte rendu', report, height=330)
        name = Path(file.name).stem
        st.download_button('📄 Télécharger le compte rendu Word', docx_bytes('Compte rendu : ' + name, report),
                           file_name=name + '_compte_rendu.docx', mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
        st.download_button('📝 Télécharger la transcription', transcript.encode('utf-8'),
                           file_name=name + '_transcription.txt', mime='text/plain')
    except Exception as e:
        st.error('Traitement impossible : ' + str(e))
    finally:
        if tmp and os.path.exists(tmp): os.remove(tmp)
