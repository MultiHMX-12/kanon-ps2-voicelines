"""Unpack what the voice tools need.

usage: KANON_GAME=<game> KANON_WORK=<work> python prepare.py <SLPM-65842 iso>
Needs 7z on PATH; uses pakutil from ../kanon-restoration/dependencies.
"""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(__file__))
from config import GAME, W

def main(iso):
    pakutil = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kanon-restoration', 'dependencies',
                           'pakutil-v0.2.1-a6-windows.exe' if os.name == 'nt' else 'pakutil-v0.2.1-a6-linux')
    os.makedirs(W, exist_ok=True)
    subprocess.run(['7z', 'x', '-y', '-o' + os.path.join(W, 'ps2iso'), iso,
                    'SCRIPT.PAK', 'VOICE/VOICE?.RBB'], check=True, stdout=subprocess.DEVNULL)
    subprocess.run([pakutil, os.path.join(GAME, 'SCRIPT.PAK'), 'extract',
                    os.path.join(W, 'steam_script')], check=True, stdout=subprocess.DEVNULL)
    for pak in ('VOICE', 'VOICE1'):
        subprocess.run([pakutil, os.path.join(GAME, 'voice', pak + '.PAK'), 'extract',
                        os.path.join(W, 'steam_voice', pak)], check=True, stdout=subprocess.DEVNULL)

if __name__ == '__main__':
    main(sys.argv[1])
