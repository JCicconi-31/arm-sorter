"""Anteprima della webcam: verifica risoluzione, FPS e salva frame di prova.

Uso:  python tools/webcam_preview.py [indice_webcam]
Tasti: s = salva il frame in captures/, q = esci
"""

import sys
import time
from pathlib import Path

import cv2

cam_index = int(sys.argv[1]) if len(sys.argv) > 1 else 1

# CAP_DSHOW: su Windows il backend di default (MSMF) apre le webcam USB lentamente
# e ignora spesso le impostazioni di risoluzione; DirectShow è più prevedibile.
cap = cv2.VideoCapture(cam_index, cv2.CAP_DSHOW)
if not cap.isOpened():
    raise SystemExit("Webcam non trovata: prova a cambiare l'indice (1, 2...)")

WB_TEMPERATURE = 6500

# 640x480 perché questa webcam a 720p in YUY2 (il driver ignora MJPG) fa ~7 fps per
# limite di banda USB, a 480p ~24. I driver possono ignorare la richiesta, quindi
# sotto stampo quello che hanno davvero concesso: la calibrazione dipende da questa risoluzione.
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

# Provo a bloccare il bilanciamento del bianco: se cambia da solo, anche l'HSV
# degli oggetti cambia e le soglie smettono di funzionare. Non tutte le webcam
# obbediscono, per questo rileggo il valore invece di darlo per scontato.
cap.set(cv2.CAP_PROP_AUTO_WB, 0)
cap.set(cv2.CAP_PROP_SETTINGS, 1)
cap.set(cv2.CAP_PROP_WB_TEMPERATURE, WB_TEMPERATURE)

w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
print(f"Risoluzione concessa: {w}x{h}")
print(f"Auto WB (0 = bloccato): {cap.get(cv2.CAP_PROP_AUTO_WB)}")
print(f"Auto esposizione (DirectShow: 0.25 = manuale, 0.75 = auto): "
      f"{cap.get(cv2.CAP_PROP_AUTO_EXPOSURE)}")
print(cap.get(cv2.CAP_PROP_WB_TEMPERATURE))

out_dir = Path("captures")
frames, t0, fps = 0, time.time(), 0.0

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break

        # ROI centrale 100x100 intorno alla croce per misurare il BGR medio
        x0, x1 = max(0, w // 2 - 50), min(w, w // 2 + 50)
        y0, y1 = max(0, h // 2 - 50), min(h, h // 2 + 50)

        # FPS misurati su ~1 secondo, così il numero è leggibile e non salta ad ogni frame
        frames += 1
        if time.time() - t0 >= 1.0:
            fps = frames / (time.time() - t0)
            frames, t0 = 0, time.time()
            b, g, r = frame[y0:y1, x0:x1].mean(axis=(0, 1))
            print(f"BGR medio (ROI): B={b:.1f} G={g:.1f} R={r:.1f}")

        view = frame.copy()  # il testo va sulla copia, così il frame salvato resta pulito
        cv2.putText(view, f"{w}x{h}  {fps:.0f} fps", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        # croce al centro: aiuta a mettere la camera dritta sopra il tavolo
        cv2.drawMarker(view, (w // 2, h // 2), (0, 255, 0), cv2.MARKER_CROSS, 30, 1)
        cv2.rectangle(view, (x0, y0), (x1, y1), (0, 255, 0), 1)
        cv2.imshow("webcam", view)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("s"):
            out_dir.mkdir(exist_ok=True)
            path = out_dir / f"frame_{int(time.time())}.png"
            cv2.imwrite(str(path), frame)
            print("Salvato", path)
finally:
    cap.release()
    cv2.destroyAllWindows()