"""Paths shared by the voice tools. Override with environment variables.

KANON_GAME  Steam game folder (the one with Kanon.exe)
KANON_WORK  scratch folder: prepare.py fills it, the other tools read it
"""
import os
GAME = os.path.join(os.environ.get('KANON_GAME', 'kanon'), 'files')
W = os.path.abspath(os.environ.get('KANON_WORK', 'workdir'))
