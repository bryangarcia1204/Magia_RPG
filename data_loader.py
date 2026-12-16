# ============================================================================
# data_loader.py - Módulo de carga de datos desde archivos JSON
# ============================================================================
# Este módulo proporciona funciones para cargar datos desde archivos JSON
# almacenados en la carpeta 'data'. Implementa un sistema de caché simple
# para evitar cargar repetidamente los mismos archivos.
# ============================================================================

import json
import os

# ----------------------------------------------------------------------------
# CONSTANTE DEL DIRECTORIO DE DATOS
# ----------------------------------------------------------------------------
DATA_DIR = "data"


def cargar_json(nombre_archivo):
    """
    Carga un archivo JSON desde la carpeta 'data'.

    Algoritmo:
        1. Construye la ruta completa concatenando DATA_DIR y nombre_archivo.
        2. Abre el archivo en modo lectura con codificación UTF-8.
        3. Carga el contenido como diccionario JSON usando json.load().
        4. Retorna el diccionario resultante.

    Args:
        nombre_archivo (str): Nombre del archivo JSON (ej. "words.json").

    Returns:
        dict: Datos cargados desde el archivo JSON.

    Raises:
        FileNotFoundError: Si el archivo no existe en la carpeta data.
    """
    ruta = os.path.join(DATA_DIR, nombre_archivo)
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


# ----------------------------------------------------------------------------
# CACHÉ DE DATOS (para evitar recargar archivos innecesariamente)
# ----------------------------------------------------------------------------
_words_cache = None
_enemies_cache = None
_story_cache = None
_events_cache = None
_invocations_cache = None


def cargar_palabras():
    """
    Carga el archivo words.json con caché.

    Retorna:
        dict: Datos de palabras mágicas (elementos, modificadores, formas, combinaciones).
    """
    global _words_cache
    if _words_cache is None:
        _words_cache = cargar_json("words.json")
    return _words_cache


def cargar_enemigos():
    """
    Carga el archivo enemies.json con caché.

    Retorna:
        dict: Datos de enemigos (estadísticas, cánticos, resistencias).
    """
    global _enemies_cache
    if _enemies_cache is None:
        _enemies_cache = cargar_json("enemies.json")
    return _enemies_cache


def cargar_story():
    """
    Carga el archivo story.json con caché.

    Retorna:
        dict: Datos de la historia (capítulos, prólogos, episodios, epílogos).
    """
    global _story_cache
    if _story_cache is None:
        _story_cache = cargar_json("story.json")
    return _story_cache


def cargar_events():
    """
    Carga el archivo events.json con caché.

    Retorna:
        dict: Datos de eventos (pasear y aventura).
    """
    global _events_cache
    if _events_cache is None:
        _events_cache = cargar_json("events.json")
    return _events_cache


def cargar_invocaciones():
    """
    Carga el archivo invocations.json con caché.

    Retorna:
        dict: Datos de invocaciones (aliados invocables con estadísticas).
    """
    global _invocations_cache
    if _invocations_cache is None:
        _invocations_cache = cargar_json("invocations.json")
    return _invocations_cache