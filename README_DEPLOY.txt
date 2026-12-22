DEPLOY ON RENDER

1. Create a PRIVATE GitHub repository.
2. Upload app.py, Procfile and requirements.txt.
3. On render.com: New > Web Service > connect the repository.
4. Runtime: Python 3
   Build Command: pip install -r requirements.txt
   Start Command: gunicorn app:app --workers 1 --threads 8 --timeout 300
5. Add a persistent disk (paid plan), mount path: /var/data
6. Environment variables:
   API_KEY         your UcBot API key
   ADMIN_PASSWORD  10 or more characters, long and random
   TRUST_PROXY     1
   DATA_DIR        /var/data
   ADMIN_USER      optional (default: ShadowXcheatZz)
7. Deploy, then open your site link.

ADMIN: tap the small "admin" word at the bottom of the page.

IMPORTANT
- Never put the API key or password inside the files or on GitHub.
- Without the disk, codes and history are deleted on restart.
- Test one 100 likes code with your own ID first.
