"""Modello 3D di massima del braccio (v1), costruito sopra lo scheletro.

Serve a vedere ingombri, collisioni e proporzioni prima di disegnare i pezzi
definitivi: non è ancora un pezzo da stampare (mancano fori delle viti, corni dei
servo, smussi, il servo della pinza).

Scelte di progetto:
- Ogni giunto è mosso direttamente da un servo (niente cinghie o ingranaggi):
  è il modo più semplice, e la coppia richiesta resta bassa con link corti.
- Il corpo del servo sta nel link "prima" del giunto, il corno muove il link
  "dopo". Le piastre dei link si alternano ai due lati (+y, -y, +y) così il
  braccio resta circa centrato sul piano y = 0 dello scheletro, che è quello
  che userà la cinematica inversa.
- Ogni servo grande sporge all'indietro rispetto al proprio asse: fa un po'
  da contrappeso e lascia libero lo spazio davanti.

Le misure vengono lette dai parametri utente creati da arm_skeleton: se cambi
L1 e rilanci questo script, il modello si ricostruisce con la nuova misura.
Non è ancora parametrico "dal vivo" (cambiare un parametro non aggiorna i
solidi da solo): i solidi sono creati direttamente, senza schizzi né estrusioni.

Funziona sia da Utilità -> Script sia tramite il server MCP di Fusion:
non apre finestre, scrive solo con print().
"""

import math

import adsk.core
import adsk.fusion

ASSEMBLY_NAME = "Braccio"
PLATE = 4.0  # mm, spessore delle piastre dei link
HORN_GAP = 3.0  # mm tra la faccia del servo e la piastra mossa dal corno
FINGER_LENGTH = 20.0  # mm
PALM_THICKNESS = 10.0  # mm

# L'API lavora sempre in cm: convertiamo una volta sola, qui.
tbm = adsk.fusion.TemporaryBRepManager.get()


def run(_context):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if design is None:
        raise RuntimeError("Nessun design attivo: apri un design in Fusion.")

    dims = read_dimensions(design)
    root = design.rootComponent
    removed = remove_previous(root)
    parts = build_parts(dims)

    if is_part_design(design):
        # Un documento "Progettazione di parti" ammette un solo componente:
        # ogni pezzo diventa un corpo separato, tutti nella stessa Base Feature.
        add_bodies(root, ASSEMBLY_NAME, [(name, body) for name, bodies in parts.items()
                                         for _, body in bodies])
        kind = "corpi"
    else:
        assembly = root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component
        assembly.name = ASSEMBLY_NAME
        for name, bodies in parts.items():
            add_component(assembly, name, bodies)
        kind = "componenti"

    action = "ricostruito" if removed else "creato"
    print(f"Modello {action}: {len(parts)} {kind} in '{ASSEMBLY_NAME}'.")


def read_dimensions(design):
    """Legge i parametri utente in mm. Senza scheletro non sappiamo le misure."""
    names = ("shoulder_height", "L1", "L2", "L3", "wall", "clearance",
             "mg996r_l", "mg996r_w", "mg996r_h", "mg90s_l", "mg90s_w", "mg90s_h")
    params = design.userParameters
    missing = [n for n in names if params.itemByName(n) is None]
    if missing:
        raise RuntimeError(f"Mancano i parametri {missing}: lancia prima arm_skeleton.")
    # .value è in cm, x10 per avere mm.
    return {n: params.itemByName(n).value * 10 for n in names}


def is_part_design(design):
    # designIntent esiste solo nelle versioni recenti dell'API: senza, è un design classico.
    part_type = getattr(adsk.fusion, "DesignIntentTypes", None)
    intent = getattr(design, "designIntent", None)
    return part_type is not None and intent == part_type.PartDesignIntentType


def remove_previous(root):
    """Toglie il modello di una corsa precedente, così rilanciare non lo duplica."""
    old_occurrences = [o for o in root.occurrences if o.component.name == ASSEMBLY_NAME]
    old_features = [f for f in root.features.baseFeatures if f.name == ASSEMBLY_NAME]
    for item in old_occurrences + old_features:
        # Cancellare la Base Feature cancella anche i corpi che contiene.
        item.deleteMe()
    return bool(old_occurrences or old_features)


def add_bodies(component, feature_name, bodies):
    # In un design parametrico i solidi "temporanei" si possono aggiungere
    # solo dentro una Base Feature.
    base = component.features.baseFeatures.add()
    base.name = feature_name
    base.startEdit()
    for body_name, body in bodies:
        component.bRepBodies.add(body, base).name = body_name
    base.finishEdit()


def add_component(parent, name, bodies):
    # Un componente per pezzo: è quello che servirà per i giunti e per esportare
    # un STL per pezzo da stampare.
    component = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component
    component.name = name
    add_bodies(component, name, bodies)


# --- Primitive (input in mm) -------------------------------------------------

def point(x, y, z):
    return adsk.core.Point3D.create(x / 10, y / 10, z / 10)


def box(x0, x1, y0, y1, z0, z1):
    center = point((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    obb = adsk.core.OrientedBoundingBox3D.create(
        center, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0),
        (x1 - x0) / 10, (y1 - y0) / 10, (z1 - z0) / 10)
    return tbm.createBox(obb)


def cylinder(start, end, radius):
    return tbm.createCylinderOrCone(point(*start), radius / 10, point(*end), radius / 10)


def union(target, *tools):
    for tool in tools:
        tbm.booleanOperation(target, tool, adsk.fusion.BooleanTypes.UnionBooleanType)
    return target


def cut(target, *tools):
    for tool in tools:
        tbm.booleanOperation(target, tool, adsk.fusion.BooleanTypes.DifferenceBooleanType)
    return target


def link_plate(start, end, width, y0, y1, hole_radius=2.0):
    """Piastra con le estremità arrotondate tra due assi di giunto (x, z).

    Il foro va solo sull'estremità `start`, quella fissata al corno del servo.
    """
    dx, dz = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dz)
    center = point((start[0] + end[0]) / 2, (y0 + y1) / 2, (start[1] + end[1]) / 2)
    obb = adsk.core.OrientedBoundingBox3D.create(
        center, adsk.core.Vector3D.create(dx / length, 0, dz / length),
        adsk.core.Vector3D.create(0, 1, 0), length / 10, (y1 - y0) / 10, width / 10)
    plate = tbm.createBox(obb)
    for x, z in (start, end):
        union(plate, cylinder((x, y0, z), (x, y1, z), width / 2))
    sx, sz = start
    return cut(plate, cylinder((sx, y0 - 1, sz), (sx, y1 + 1, sz), hole_radius))


def servo_on_y_axis(shaft_x, shaft_z, y_body0, y_body1, length, width, shaft_up_y, backwards=True):
    """Servo con l'albero parallelo a Y: restituisce (corpo finto, ingombro x, ingombro z).

    L'albero sta a circa mezza larghezza da un'estremità del corpo; `backwards`
    fa sporgere il corpo verso -x.
    """
    offset = width / 2
    x0, x1 = ((shaft_x - (length - offset), shaft_x + offset) if backwards
              else (shaft_x - offset, shaft_x + length - offset))
    z0, z1 = shaft_z - width / 2, shaft_z + width / 2
    body = box(x0, x1, y_body0, y_body1, z0, z1)
    # L'albero finto arriva a filo del pezzo mosso: così il controllo delle
    # interferenze segnala solo i veri contatti tra pezzi.
    face = y_body1 if shaft_up_y else y_body0
    tip = face + HORN_GAP if shaft_up_y else face - HORN_GAP
    union(body, cylinder((shaft_x, face, shaft_z), (shaft_x, tip, shaft_z), 2.5))
    return body, (x0, x1), (z0, z1)


def cradle(x_range, z_range, y0, y1, clearance, wall):
    """Telaio che abbraccia il servo su quattro lati, aperto davanti e dietro (y)."""
    (x0, x1), (z0, z1) = x_range, z_range
    frame = box(x0 - clearance - wall, x1 + clearance + wall, y0, y1,
                z0 - clearance - wall, z1 + clearance + wall)
    return cut(frame, box(x0 - clearance, x1 + clearance, y0 - 1, y1 + 1,
                          z0 - clearance, z1 + clearance))


# --- Pezzi ------------------------------------------------------------------

def build_parts(d):
    c, wall = d["clearance"], d["wall"]
    h, l1, l2, l3 = d["shoulder_height"], d["L1"], d["L2"], d["L3"]
    big_l, big_w = d["mg996r_l"], d["mg996r_w"]
    small_l, small_w = d["mg90s_l"], d["mg90s_w"]
    # Il parametro *_h comprende l'albero: il corpo è circa 6 mm più basso.
    big_h, small_h = d["mg996r_h"] - 6, d["mg90s_h"] - 6

    parts = {}

    # Base fissa: piatto + alloggiamento del servo della base, albero verso l'alto in (0, 0).
    floor_top = 6.0
    base_x = (-big_w / 2, big_l - big_w / 2)
    base_y = (-big_w / 2, big_w / 2)
    base_top = floor_top + big_h
    housing = box(base_x[0] - c - wall, base_x[1] + c + wall,
                  base_y[0] - c - wall, base_y[1] + c + wall, floor_top, base_top)
    cut(housing, box(base_x[0] - c, base_x[1] + c, base_y[0] - c, base_y[1] + c,
                     floor_top, base_top + 1))
    base = union(cylinder((0, 0, 0), (0, 0, floor_top), 60), housing)
    parts["Base"] = [("Base", base)]

    base_servo = box(*base_x, *base_y, floor_top, base_top)
    union(base_servo, cylinder((0, 0, base_top), (0, 0, base_top + HORN_GAP), 2.5))
    parts["Servo base MG996R"] = [("MG996R", base_servo)]

    # Piattaforma girevole: disco + culla del servo della spalla (albero verso +y).
    disk_bottom = base_top + HORN_GAP
    disk_top = disk_bottom + 6
    shoulder_y = (-big_h / 2, big_h / 2)
    shoulder_servo, sx, sz = servo_on_y_axis(0, h, *shoulder_y, big_l, big_w, shaft_up_y=True)
    if sz[0] - c - wall < disk_top:
        raise RuntimeError(f"shoulder_height troppo bassa: la culla della spalla tocca la "
                           f"piattaforma (servono almeno {disk_top + big_w / 2 + c + wall:.1f} mm).")
    shoulder_cradle = cradle(sx, sz, shoulder_y[0] - c - wall, shoulder_y[1], c, wall)
    # Il pilastro collega la culla al disco.
    pillar = box(sx[0] - c - wall, sx[1] + c + wall, shoulder_y[0] - c - wall, shoulder_y[1],
                 disk_top, sz[0] - c)
    platform = union(cylinder((0, 0, disk_bottom), (0, 0, disk_top), 45), pillar, shoulder_cradle)
    parts["Piattaforma"] = [("Piattaforma", platform)]
    parts["Servo spalla MG996R"] = [("MG996R", shoulder_servo)]

    # Braccio (L1): piastra sul lato +y, mossa dal corno della spalla.
    big_link_width = big_w + 2 * (c + wall)
    upper_y0 = shoulder_y[1] + HORN_GAP
    elbow = (0, h + l1)
    upper_plate = link_plate((0, h), elbow, big_link_width, upper_y0, upper_y0 + PLATE)
    # Il servo del gomito è appeso alla faccia interna della piastra, albero verso -y.
    elbow_y = (upper_y0 - big_h, upper_y0)
    elbow_servo, ex, ez = servo_on_y_axis(*elbow, *elbow_y, big_l, big_w, shaft_up_y=False)
    upper_arm = union(upper_plate, cradle(ex, ez, *elbow_y, c, wall))
    parts["Braccio L1"] = [("Braccio", upper_arm)]
    parts["Servo gomito MG996R"] = [("MG996R", elbow_servo)]

    # Avambraccio (L2): piastra sul lato -y, mossa dal corno del gomito.
    fore_y1 = elbow_y[0] - HORN_GAP
    wrist = (l2, h + l1)
    fore_plate = link_plate(elbow, wrist, big_link_width, fore_y1 - PLATE, fore_y1)
    # Servo del polso (MG90S) sulla faccia +y dell'avambraccio, albero verso +y.
    wrist_y = (fore_y1, fore_y1 + small_h)
    wrist_servo, wx, wz = servo_on_y_axis(*wrist, *wrist_y, small_l, small_w, shaft_up_y=True)
    forearm = union(fore_plate, cradle(wx, wz, *wrist_y, c, wall))
    parts["Avambraccio L2"] = [("Avambraccio", forearm)]
    parts["Servo polso MG90S"] = [("MG90S", wrist_servo)]

    # Polso e pinza: piastra verso il basso, palmo e due dita che finiscono sulla punta.
    # TODO: servo della pinza (MG90S) e meccanismo delle dita.
    hand_y0 = wrist_y[1] + HORN_GAP
    hand_y1 = hand_y0 + PLATE
    tip_z = wrist[1] - l3
    palm_z0 = tip_z + FINGER_LENGTH
    small_link_width = small_w + 2 * (c + wall)
    hand_plate = link_plate(wrist, (l2, palm_z0 + PALM_THICKNESS / 2), small_link_width,
                            hand_y0, hand_y1)
    palm_y = (hand_y1 - 24, hand_y1)
    palm = box(l2 - 20, l2 + 20, *palm_y, palm_z0, palm_z0 + PALM_THICKNESS)
    finger_y = (palm_y[0] + 6, palm_y[1] - 6)
    fingers = [box(l2 + sign * 14 - 2, l2 + sign * 14 + 2, *finger_y, tip_z, palm_z0)
               for sign in (-1, 1)]
    hand = union(hand_plate, palm, *fingers)
    parts["Polso e pinza"] = [("Pinza", hand)]

    return parts
