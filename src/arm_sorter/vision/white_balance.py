"""Bilanciamento del bianco tramite guadagni per canale BGR.

Funzioni pure (nessuna finestra, nessuna webcam) testabili su immagini sintetiche.
"""

from collections.abc import Sequence

import numpy as np


def apply_channel_gains(
    image: np.ndarray, gains: Sequence[float] | np.ndarray
) -> np.ndarray:
    """Moltiplica i canali BGR di un'immagine per i rispettivi guadagni.

    Esegue il calcolo in virgola mobile, limita i valori in [0, 255] e
    riconverte in uint8 per evitare troncamenti o wraparound.
    """
    gains_arr = np.asarray(gains, dtype=np.float32)
    if gains_arr.shape != (3,):
        raise ValueError(f"gains deve avere forma (3,), ricevuto {gains_arr.shape}")

    scaled = image.astype(np.float32) * gains_arr
    return np.clip(scaled, 0, 255).astype(np.uint8)
