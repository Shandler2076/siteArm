"""Réglages de gunicorn pour un vrai serveur (diagnostic du 17/12/2026).

Mesure (10 158 membres fictifs) : liste nationale en PDF 4 s, statistiques 2,4 s, Excel 0,7 s.
Avec plusieurs processus, un gros export n'immobilise donc qu'un processus quelques secondes :
pas besoin de tâche de fond. Lancement : gunicorn -c deploiement/serveur/gunicorn.conf.py
"""

import multiprocessing
import os

bind = os.environ.get("GUNICORN_BIND", "127.0.0.1:8000")
# 2 processus par cœur + 1, au moins 3 : un export lourd ne bloque jamais les autres visiteurs.
workers = int(os.environ.get("GUNICORN_WORKERS", max(3, multiprocessing.cpu_count() * 2 + 1)))
threads = int(os.environ.get("GUNICORN_THREADS", "2"))
# Laisse le temps à un export national (marge × 15 sur la mesure) ; au-delà, c'est une panne.
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "60"))
graceful_timeout = 30
# Un processus est remplacé après ~1 000 requêtes : la mémoire (PDF, images) ne gonfle pas.
max_requests = 1000
max_requests_jitter = 100
# Journaux : sur la sortie, repris par systemd (journalctl -u siteArm).
accesslog = "-"
errorlog = "-"
# Pas d'adresse IP de visiteur dans le journal d'accès au-delà de ce que fait le site
# (le site les garde lui-même pour le blocage des connexions).
access_log_format = '%(t)s "%(r)s" %(s)s %(b)s %(M)sms'
forwarded_allow_ips = "127.0.0.1"
