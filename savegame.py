# ============================================================================
# savegame.py - Sistema de guardado y carga de partidas
# ============================================================================
# Este módulo permite guardar el estado completo del juego en un archivo JSON
# y cargarlo posteriormente. Almacena las estadísticas del jugador, su
# progreso en la historia, palabras aprendidas, inventario, bestiario,
# aliados disponibles y equipo actual.
# ============================================================================

import json
import os
from models import Ally
from utils import print_slow

# ----------------------------------------------------------------------------
# CONSTANTE DEL DIRECTORIO DE GUARDADOS
# ----------------------------------------------------------------------------
SAVE_DIR = "saves"
os.makedirs(SAVE_DIR, exist_ok=True)  # Crea la carpeta si no existe


def guardar_partida(jugador, story_manager):
    """
    Guarda el estado actual del juego en un archivo JSON.

    Algoritmo:
        1. Construye un diccionario con todos los datos relevantes:
           - Datos básicos del jugador (nombre, HP, MP, nivel, exp, comprensión)
           - Conjuntos convertidos a listas (palabras_conocidas, eventos_canon)
           - Diccionarios (canticos_conocidos, bestiario)
           - Listas (inventario)
           - Progreso de la historia (capítulo, episodio, día, bandera de epílogo)
           - Equipo y aliados disponibles (guardados por nombre)
        2. Serializa el diccionario a JSON con indentación 2.
        3. Escribe el JSON en el archivo 'saves/save.json'.

    Args:
        jugador (Player): Instancia del jugador.
        story_manager (StoryManager): Instancia del gestor de historia.
    """
    datos = {
        # --------------------------------------------------------------------
        # DATOS DEL JUGADOR
        # --------------------------------------------------------------------
        "nombre": jugador.nombre,
        "hp": jugador.hp,
        "max_hp": jugador.max_hp,
        "mp": jugador.mp,
        "max_mp": jugador.max_mp,
        "nivel": jugador.nivel,
        "exp": jugador.exp,
        "comprension": jugador.comprension,
        "palabras_conocidas": list(jugador.palabras_conocidas),
        "canticos_conocidos": jugador.canticos_conocidos,
        "canticos_reducidos": jugador.canticos_reducidos,
        "inventario": jugador.inventario,
        "arma": jugador.arma,
        "eventos_canon": list(jugador.eventos_canon_vistos),
        # --------------------------------------------------------------------
        # BESTIARIO (convierte sets a listas para JSON)
        # --------------------------------------------------------------------
        "bestiario": {
            nombre: {
                "debilidades": list(info["debilidades"]),
                "tecnicas": list(info["tecnicas"])
            }
            for nombre, info in jugador.bestiario.items()
        },
        # --------------------------------------------------------------------
        # PROGRESO DE LA HISTORIA
        # --------------------------------------------------------------------
        "capitulo": story_manager.capitulo_actual,
        "episodio": story_manager.episodio_actual,
        "dia": story_manager.dia,
        "en_epilogo": story_manager.en_epilogo,
        # --------------------------------------------------------------------
        # ALIADOS (guardados por nombre)
        # --------------------------------------------------------------------
        "equipo": [a.nombre for a in jugador.equipo],
        "aliados_disponibles": [a.nombre for a in jugador.aliados_disponibles]
    }

    with open(os.path.join(SAVE_DIR, "save.json"), "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2)

    print_slow("Partida guardada.")


def cargar_partida(jugador, story_manager):
    """
    Carga una partida guardada desde el archivo JSON y restaura el estado
    del jugador y del gestor de historia.

    Algoritmo:
        1. Verifica si el archivo de guardado existe. Si no, retorna False.
        2. Carga el JSON en un diccionario.
        3. Restaura los atributos básicos del jugador.
        4. Reconstruye los conjuntos (palabras_conocidas, eventos_canon)
           a partir de las listas guardadas.
        5. Reconstruye el bestiario (convierte listas de vuelta a sets).
        6. Restaura el progreso de la historia (capítulo, episodio, etc.).
        7. Reconstruye los aliados a partir de los nombres guardados,
           cargando sus datos desde aliados.json.
        8. Retorna True si la carga fue exitosa.

    Args:
        jugador (Player): Instancia del jugador (se modificará).
        story_manager (StoryManager): Instancia del gestor de historia.

    Returns:
        bool: True si la partida se cargó correctamente, False si no hay partida.
    """
    from data_loader import cargar_json
    from models import Ally

    ruta = os.path.join(SAVE_DIR, "save.json")
    if not os.path.exists(ruta):
        print_slow("No hay partida guardada.")
        return False

    with open(ruta, "r", encoding="utf-8") as f:
        datos = json.load(f)

    # ------------------------------------------------------------------------
    # RESTAURAR DATOS BÁSICOS DEL JUGADOR
    # ------------------------------------------------------------------------
    jugador.nombre = datos["nombre"]
    jugador.hp = datos["hp"]
    jugador.max_hp = datos["max_hp"]
    jugador.mp = datos["mp"]
    jugador.max_mp = datos["max_mp"]
    jugador.nivel = datos["nivel"]
    jugador.exp = datos["exp"]
    jugador.comprension = datos["comprension"]
    jugador.palabras_conocidas = set(datos["palabras_conocidas"])
    jugador.canticos_conocidos = datos["canticos_conocidos"]
    jugador.canticos_reducidos = datos.get("canticos_reducidos", {})
    jugador.inventario = datos["inventario"]
    jugador.arma = datos.get("arma", {"nombre": "Espada de Aprendiz", "dano_base": 8, "tipo": "fisico"})
    jugador.eventos_canon_vistos = set(datos["eventos_canon"])
    jugador.max_mp_original = jugador.max_mp
    jugador.max_hp_original = jugador.max_hp

    # ------------------------------------------------------------------------
    # RESTAURAR BESTIARIO
    # ------------------------------------------------------------------------
    jugador.bestiario = {}
    for nom, info in datos["bestiario"].items():
        jugador.bestiario[nom] = {
            "debilidades": set(info["debilidades"]),
            "tecnicas": set(info["tecnicas"]),
            "visto": True
        }

    # ------------------------------------------------------------------------
    # RESTAURAR PROGRESO DE LA HISTORIA
    # ------------------------------------------------------------------------
    story_manager.capitulo_actual = datos["capitulo"]
    story_manager.episodio_actual = datos["episodio"]
    story_manager.dia = datos["dia"]
    story_manager.en_epilogo = datos.get("en_epilogo", False)

    # ------------------------------------------------------------------------
    # RESTAURAR ALIADOS
    # ------------------------------------------------------------------------
    aliados_data = cargar_json("aliados.json")
    jugador.equipo = []
    jugador.aliados_disponibles = []

    for nombre in datos.get("equipo", []):
        if nombre in aliados_data:
            jugador.equipo.append(Ally(aliados_data[nombre]))

    for nombre in datos.get("aliados_disponibles", []):
        if nombre in aliados_data:
            jugador.aliados_disponibles.append(Ally(aliados_data[nombre]))

    print_slow("Partida cargada.")
    return True