APPLICATION WEB MP4 -> COMPTE RENDU WORD

Cette application Streamlit fonctionne dans un navigateur mais exige un serveur qui execute Python.
Elle n'est PAS hebergee automatiquement et ne peut pas etre utilisee via une simple ouverture de app.py.

POUR TESTER SUR UN ORDINATEUR AUTORISE :
1. Installer Python 3.11, puis pip install -r requirements.txt
2. Lancer : streamlit run app.py --server.maxUploadSize=500
3. Ouvrir l'adresse locale indiquee dans le navigateur.

POUR DEPLOYER SUR UN SERVEUR AUTORISE :
- Faire valider le code, l'hebergement, les acces et la conservation des donnees par l'IT.
- Construire l'image : docker build -t compte-rendu-mp4 .
- Lancer dans un environnement protege : docker run --rm -p 8501:8501 compte-rendu-mp4
- Ne pas exposer directement ce port sur Internet : placer derriere HTTPS et authentification d'entreprise.
- Prevoir suffisamment de RAM/CPU pour Whisper. Le modele est telecharge au premier usage.

OPTION SYNTHESE IA :
- Installer Ollama sur le serveur (ou un serveur interne autorise), puis telecharger llama3.2.
- Configurer OLLAMA_URL vers l'API interne accessible depuis l'application.
- Par defaut, l'application tente http://localhost:11434/api/generate.
- Si Ollama n'est pas accessible, seule la transcription horodatee sera produite.

LIMITES :
- Francais par defaut, une video a la fois, maximum 500 Mo.
- Duree cible : 1 a 2 heures, 60,3 Mo acceptes (limite 500 Mo). Un serveur avec assez de RAM/CPU est indispensable.
- La transcription et la synthese peuvent etre imparfaites. Les longues transcriptions peuvent depasser le contexte Ollama.
- Le fichier temporaire MP4 est efface a la fin du traitement, mais des journaux, caches et modeles peuvent persister selon l'hebergement.
- Aucun systeme d'authentification integre : ne pas exposer publiquement.
- Aucun MP4 professionnel confidentiel avant validation IT et juridique.
