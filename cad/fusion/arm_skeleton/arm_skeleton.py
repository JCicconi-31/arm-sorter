"""Crea in Fusion i parametri utente e lo scheletro cinematico del braccio.

Lo scheletro è uno schizzo laterale fatto solo di segmenti: base -> spalla -> gomito
-> polso -> punta della pinza. Le sue quote sono legate ai parametri utente
(L1, L2, ...), quindi le misure del braccio stanno in un solo posto.
I pezzi veri (link, staffe dei servo) si disegnano dopo, a mano, appoggiandosi
a questo schizzo: se la simulazione dirà che L1 deve essere 13 cm invece di 12,
basterà cambiare un parametro e il modello si aggiornerà.

Si lancia da Fusion (Utilità -> Script e componenti aggiuntivi), non dalla .venv:
Fusion ha il suo interprete Python con il modulo `adsk` già dentro.
Rilanciarlo è sicuro: non tocca i parametri che esistono già.
"""

import traceback

import adsk.core
import adsk.fusion

SKETCH_NAME = "Scheletro"

# (nome, valore, unità, commento). Nomi in inglese come nel codice Python,
# così il giorno che leggeremo le misure da Fusion in MuJoCo i nomi coincidono.
# Le misure dei servo sono quelle dichiarate: vanno ricontrollate col calibro
# sui servo veri prima di disegnare le sedi, i cloni variano di qualche decimo.
PARAMETERS = [
    ("shoulder_height", "90 mm", "mm", "Asse spalla sopra il tavolo (da decidere)"),
    ("L1", "120 mm", "mm", "Spalla -> gomito"),
    ("L2", "110 mm", "mm", "Gomito -> polso"),
    ("L3", "80 mm", "mm", "Polso -> punta pinza"),
    ("wall", "3 mm", "mm", "Spessore minimo delle pareti stampate"),
    ("clearance", "0.3 mm", "mm", "Gioco per gli incastri stampati"),
    ("mg996r_l", "40.7 mm", "mm", "MG996R corpo, lunghezza (MISURARE)"),
    ("mg996r_w", "19.7 mm", "mm", "MG996R corpo, larghezza (MISURARE)"),
    ("mg996r_h", "42.9 mm", "mm", "MG996R altezza con perno (MISURARE)"),
    ("mg90s_l", "22.8 mm", "mm", "MG90S corpo, lunghezza (MISURARE)"),
    ("mg90s_w", "12.2 mm", "mm", "MG90S corpo, larghezza (MISURARE)"),
    ("mg90s_h", "28.5 mm", "mm", "MG90S altezza con perno (MISURARE)"),
]


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        design = adsk.fusion.Design.cast(app.activeProduct)
        if design is None:
            ui.messageBox("Apri un design (area Progettazione) prima di lanciare lo script.")
            return
        # I parametri utente esistono solo nei design con cronologia.
        if design.designType != adsk.fusion.DesignTypes.ParametricDesignType:
            ui.messageBox("Il design deve avere la cronologia attiva (design parametrico).")
            return

        created = add_parameters(design)
        sketch_done = draw_skeleton(design, is_z_up(app))

        message = f"Parametri creati: {len(created)} su {len(PARAMETERS)}."
        if sketch_done:
            message += f"\nSchizzo '{SKETCH_NAME}' creato."
        else:
            message += f"\nLo schizzo '{SKETCH_NAME}' esisteva già: non l'ho toccato."
        ui.messageBox(message)
    except Exception:
        # Senza questo, un errore nello script in Fusion passa quasi inosservato.
        if ui:
            ui.messageBox(traceback.format_exc())


def add_parameters(design):
    """Aggiunge i parametri mancanti e restituisce i nomi di quelli creati."""
    params = design.userParameters
    created = []
    for name, value, unit, comment in PARAMETERS:
        # Se esiste già lo lasciamo stare: magari l'hai già cambiato a mano.
        if params.itemByName(name) is None:
            params.add(name, adsk.core.ValueInput.createByString(value), unit, comment)
            created.append(name)
    return created


def is_z_up(app):
    """Dice se il design ha l'asse Z verso l'alto (dipende dalle preferenze di Fusion)."""
    try:
        orientation = app.preferences.generalPreferences.defaultModelingOrientation
        return orientation == adsk.core.DefaultModelingOrientations.ZUpModelingOrientation
    except AttributeError:
        return True


def draw_skeleton(design, z_up):
    """Disegna lo scheletro in posa a "L": braccio su, avambraccio avanti, pinza giù.

    È la posa di riferimento più facile da leggere, e la pinza verticale è
    proprio come la terrà la cinematica inversa. Restituisce False se lo
    schizzo c'era già.
    """
    root = design.rootComponent
    if root.sketches.itemByName(SKETCH_NAME) is not None:
        return False

    # Serve un piano verticale: quale sia dipende da dove punta "l'alto".
    plane = root.xZConstructionPlane if z_up else root.xYConstructionPlane
    sketch = root.sketches.add(plane)
    sketch.name = SKETCH_NAME

    # .value è sempre in cm, l'unità interna dell'API, qualunque unità mostri Fusion.
    p = design.userParameters
    h = p.itemByName("shoulder_height").value
    l1 = p.itemByName("L1").value
    l2 = p.itemByName("L2").value
    l3 = p.itemByName("L3").value

    def side_point(forward, up):
        # Ragioniamo in "avanti/su" nel modello e lasciamo a Fusion la conversione
        # nelle coordinate dello schizzo, che su alcuni piani hanno l'asse Y girato.
        model = (adsk.core.Point3D.create(forward, 0, up) if z_up
                 else adsk.core.Point3D.create(forward, up, 0))
        return sketch.modelToSketchSpace(model)

    lines = sketch.sketchCurves.sketchLines
    constraints = sketch.geometricConstraints
    dims = sketch.sketchDimensions

    # Ogni segmento parte dal punto finale del precedente: passando il SketchPoint
    # (non una coordinata) i segmenti restano collegati quando cambiano le quote.
    base = lines.addByTwoPoints(sketch.originPoint, side_point(0, h))
    upper_arm = lines.addByTwoPoints(base.endSketchPoint, side_point(0, h + l1))
    forearm = lines.addByTwoPoints(upper_arm.endSketchPoint, side_point(l2, h + l1))
    wrist = lines.addByTwoPoints(forearm.endSketchPoint, side_point(l2, h + l1 - l3))

    constraints.addVertical(base)
    constraints.addVertical(upper_arm)
    constraints.addHorizontal(forearm)
    constraints.addVertical(wrist)

    for line, param_name in ((base, "shoulder_height"), (upper_arm, "L1"),
                             (forearm, "L2"), (wrist, "L3")):
        start = line.startSketchPoint.geometry
        end = line.endSketchPoint.geometry
        text = adsk.core.Point3D.create((start.x + end.x) / 2 + 1, (start.y + end.y) / 2 + 1, 0)
        dim = dims.addDistanceDimension(
            line.startSketchPoint, line.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation, text)
        # L'espressione è il nome del parametro: la quota lo segue invece di essere un numero fisso.
        dim.parameter.expression = param_name

    return True
