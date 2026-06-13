"""
musicxml_highlighter.py
-----------------------
Genera una versió del MusicXML original amb un compàs i posició concrets
ressaltats en vermell (color MusicXML suportat per MuseScore).

El MusicXML estàndard permet afegir l'atribut `color` a <note> i <rest>:
    <note color="#FF0000">
MuseScore respecta aquests colors i els mostra a la partitura.
"""

import xml.etree.ElementTree as ET
import copy
import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Color de ressaltat: vermell fort
HIGHLIGHT_COLOR = "#FF2222"
# Color de tots els altres elements: gris clar (perquè destaqui el seleccionat)
DIM_COLOR = "#AAAAAA"


def strip_colors_and_copy(highlighted_path: str, dest_path: str) -> bool:
    """
    Llegeix el MusicXML ressaltat (amb atributs color), elimina tots els atributs
    de color i desa el resultat a `dest_path` com a partitura neta.
    Permet recuperar els canvis de l'usuari fets a la còpia ressaltada.
    """
    try:
        tree = ET.parse(highlighted_path)
        root = tree.getroot()
    except Exception as e:
        logger.error(f"strip_colors_and_copy: no s'ha pogut llegir {highlighted_path}: {e}")
        return False

    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"

    for note_el in root.findall(f".//{ns}note"):
        note_el.attrib.pop("color", None)
        for notehead in note_el.findall(f"{ns}notehead"):
            notehead.attrib.pop("color", None)

    for rest_el in root.findall(f".//{ns}rest"):
        rest_el.attrib.pop("color", None)

    try:
        ET.indent(tree, space="  ")
        tree.write(dest_path, encoding="utf-8", xml_declaration=True)
        logger.info(f"MusicXML net (sense colors) desat a {dest_path}")
        return True
    except Exception as e:
        logger.error(f"strip_colors_and_copy: no s'ha pogut desar: {e}")
        return False


def generate_highlighted_musicxml(
    source_xml_path: str,
    target_measure: int,
    target_position: float | None,
    output_path: str,
) -> bool:
    """
    Llegeix el MusicXML a `source_xml_path`, acoloreix en vermell les notes
    del compàs `target_measure` (i opcionalment la posició `target_position`),
    i desa el resultat a `output_path`.

    Retorna True si tot ha anat bé, False en cas d'error.

    Paràmetres
    ----------
    source_xml_path : str
        Ruta al fitxer MusicXML original.
    target_measure : int
        Número de compàs de l'element a ressaltar (1-indexed, com el camp
        `compas` de la BD).
    target_position : float | None
        Posició dins del compàs (camp `posicio`). Si és None, es ressalta
        tot el compàs.
    output_path : str
        On desar el MusicXML modificat.
    """
    try:
        tree = ET.parse(source_xml_path)
        root = tree.getroot()
    except Exception as e:
        logger.error(f"generate_highlighted_musicxml: no s'ha pogut llegir {source_xml_path}: {e}")
        return False

    # MuseScore pot tenir namespace o no — treballem amb els dos casos
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"

    # Obtenim la llista de <measure> en ordre
    measures = root.findall(f".//{ns}measure")
    logger.info(f"generate_highlighted_musicxml: {len(measures)} compàsos al XML")

    # ── Mapegem measure index → notes ──────────────────────────────────────
    # Els índexs del XML comencen a 0 (primer mesura = índex 0)
    # El camp `compas` de la BD comença a 1.
    # Però music21 pot generar `number="0"` per totes — no ens filem de l'atribut,
    # sinó de l'ordre seqüencial.
    target_xml_index = target_measure - 1  # compas=1 → index 0

    for measure_idx, measure in enumerate(measures):
        notes = measure.findall(f"{ns}note")
        pos_counter = 0.0
        for note_el in notes:
            pos_counter += 1.0
            if measure_idx == target_xml_index:
                # Ressaltem tot el compàs (o la posició exacta si s'especifica)
                if target_position is None or abs(pos_counter - target_position) < 0.5:
                    note_el.set("color", HIGHLIGHT_COLOR)
                    # Acolorim també el cap de nota si existeix
                    notehead = note_el.find(f"{ns}notehead")
                    if notehead is not None:
                        notehead.set("color", HIGHLIGHT_COLOR)
            else:
                # Atenua la resta de notes perquè destaqui el ressaltat
                note_el.set("color", DIM_COLOR)

    # Desem el XML modificat
    try:
        # Preservem la declaració XML
        ET.indent(tree, space="  ")
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
        logger.info(f"MusicXML ressaltat desat a {output_path}")
        return True
    except Exception as e:
        logger.error(f"generate_highlighted_musicxml: no s'ha pogut desar: {e}")
        return False
