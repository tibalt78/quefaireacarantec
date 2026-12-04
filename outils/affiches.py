#!/usr/bin/env python3
"""Génère miniature (360 px, WebP) et grande version (1200 px, WebP) d'une affiche.
Usage : python3 outils/affiches.py source.jpg affiche-nom
Sortie : img/affiches/affiche-nom-t.webp et affiche-nom.webp"""
import sys, os
from PIL import Image
src, nom = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
out = os.path.join(os.path.dirname(__file__), "..", "img", "affiches")
os.makedirs(out, exist_ok=True)
def sauve(maxi, suffixe, q):
    c = im.copy(); c.thumbnail((maxi, maxi), Image.LANCZOS)
    p = os.path.join(out, f"{nom}{suffixe}.webp"); c.save(p, "WEBP", quality=q, method=6)
    print(p, c.size, os.path.getsize(p)//1024, "Ko")
sauve(360, "-t", 72)
sauve(1200, "", 80)
