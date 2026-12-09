"""Bilanciamento del bianco tramite guadagni per canale BGR.

Funzioni pure (nessuna finestra, nessuna webcam) testabili su immagini sintetiche.
"""

from collections.abc import Sequence

import numpy as np

# Costante per soglia del gain, per evitare immagine tutta nera
MIN_CHANNEL_MEAN = 1.0


def apply_channel_gains(
    image: np.ndarray, gains: Sequence[float] | np.ndarray) -> np.ndarray:
    """Moltiplica i canali BGR di un'immagine per i rispettivi guadagni.

    Esegue il calcolo in virgola mobile, limita i valori in [0, 255] e
    riconverte in uint8 per evitare troncamenti o wraparound.
    """
    gains_arr = np.asarray(gains, dtype=np.float32)
    if gains_arr.shape != (3,):
        raise ValueError(f"gains deve avere forma (3,), ricevuto {gains_arr.shape}")

    scaled = image.astype(np.float32) * gains_arr
    return np.clip(scaled, 0, 255).astype(np.uint8)


def compute_channel_gains(image: np.ndarray) -> np.ndarray:
    """Calcola i guadagni per canale da un'immagine del foglio bianco.

    I guadagni portano le medie dei tre canali a coincidere, così il bianco
    diventa grigio neutro senza cambiare la luminosità complessiva.
    Restituisce un array float32 di forma (3,) in ordine B, G, R.
    Solleva ValueError se l'immagine non è BGR (H, W, 3) o se un canale è troppo scuro.
    """
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError(f"Attesa immagine BGR (H, W, 3), ricevuta {image.shape}")

    mean = image.mean(axis=(0, 1)).astype(np.float32)
    if (mean < MIN_CHANNEL_MEAN).any():
        raise ValueError(f"Medie BGR troppo basse: {mean} (minimo {MIN_CHANNEL_MEAN})")
    gains = mean.mean() / mean
    return gains.astype(np.float32)
