# ============================================================================
# utils.py - Utilidades generales para el juego
# ============================================================================
# Este módulo contiene funciones auxiliares utilizadas en todo el juego:
# colores ANSI para la terminal, efectos de texto, pausas, limpieza de
# pantalla, visualización del grimorio y del bestiario.
# ============================================================================

import time
import os
from data_loader import cargar_palabras


class Colors:
    """
    Clase que define códigos de color ANSI para la terminal.
    Permite dar formato a los textos con diferentes colores.

    Uso: print(Colors.RED + "Texto rojo" + Colors.RESET)
    """
    RESET = "\033[0m"      # Restablece el color por defecto
    RED = "\033[91m"       # Rojo (para daño, errores, enemigos)
    GREEN = "\033[92m"     # Verde (para curación, recompensas, éxito)
    YELLOW = "\033[93m"    # Amarillo (para advertencias, títulos)
    BLUE = "\033[94m"      # Azul (para información general)
    MAGENTA = "\033[95m"   # Magenta (para revelaciones, eventos especiales)
    CYAN = "\033[96m"      # Cian (para diálogos, turno del jugador)
    WHITE = "\033[97m"     # Blanco (para texto neutro)


def print_slow(text, delay=0.01):
    """
    Imprime texto carácter por carácter con un retraso, simulando
    una máquina de escribir o diálogo de juego.

    Args:
        text (str): Texto a imprimir.
        delay (float): Retraso en segundos entre caracteres (por defecto 0.03).
    """
    for char in text:
        print(char, end='', flush=True)
        time.sleep(delay)
    print()


def pausa():
    """
    Pausa la ejecución hasta que el usuario presione Enter.
    Útil para dar tiempo al jugador a leer mensajes largos.
    """
    input(Colors.CYAN + "\nPresiona Enter para continuar..." + Colors.RESET)


def limpiar_pantalla():
    """
    Limpia la pantalla de la terminal.
    Detecta automáticamente el sistema operativo (Windows o Unix) y ejecuta
    el comando adecuado.
    """
    os.system('cls' if os.name == 'nt' else 'clear')


def mostrar_titulo(titulo):
    """
    Limpia la pantalla y muestra un título centrado entre barras.

    Args:
        titulo (str): Título a mostrar.
    """
    limpiar_pantalla()
    print(Colors.YELLOW + "=" * 60)
    print(titulo.center(60))
    print("=" * 60 + Colors.RESET)


def mostrar_grimorio(jugador):
    """
    Muestra el Grimorio del jugador, que contiene:
        1. Palabras mágicas conocidas (elementos, modificadores, formas)
        2. Cánticos completos registrados (con coste de MP y daño)
        3. Palabras pendientes de aprender
        4. Bestiario (enemigos encontrados, sus debilidades y técnicas)

    Los cánticos se muestran en verde si el jugador tiene suficiente MP,
    o en rojo si no tiene suficiente MP para lanzarlos.

    Args:
        jugador (Player): Instancia del jugador.
    """
    limpiar_pantalla()
    print(Colors.CYAN + "=" * 60)
    print("📖  G R I M O R I O  M Á G I C O  📖".center(60))
    print("=" * 60 + Colors.RESET)

    palabras_data = cargar_palabras()

    # ------------------------------------------------------------------------
    # 1. SECCIÓN: PALABRAS MÁGICAS CONOCIDAS
    # ------------------------------------------------------------------------
    if jugador.palabras_conocidas:
        print(Colors.GREEN + "\n✦ PALABRAS QUE DOMINAS ✦" + Colors.RESET)

        # Separar por categorías
        elementos = [p for p in jugador.palabras_conocidas if p in palabras_data["elementos"]]
        modificadores = [p for p in jugador.palabras_conocidas if p in palabras_data["modificadores"]]
        formas = [p for p in jugador.palabras_conocidas if p in palabras_data["formas"]]

        if elementos:
            print(Colors.YELLOW + "🔥 Elementos:" + Colors.RESET)
            for e in sorted(elementos):
                desc = palabras_data["elementos"][e].get("desc", "")
                nivel = palabras_data["elementos"][e].get("nivel_minimo", 1)
                print(f"  • {Colors.CYAN}{e}{Colors.RESET}: {desc} (Nv.{nivel})")

        if modificadores:
            print(Colors.YELLOW + "\n⚡ Modificadores:" + Colors.RESET)
            for m in sorted(modificadores):
                desc = palabras_data["modificadores"][m].get("desc", "")
                nivel = palabras_data["modificadores"][m].get("nivel_minimo", 1)
                print(f"  • {Colors.MAGENTA}{m}{Colors.RESET}: {desc} (Nv.{nivel})")

        if formas:
            print(Colors.YELLOW + "\n🛡️ Formas:" + Colors.RESET)
            for f in sorted(formas):
                desc = palabras_data["formas"][f].get("desc", "")
                nivel = palabras_data["formas"][f].get("nivel_minimo", 1)
                print(f"  • {Colors.BLUE}{f}{Colors.RESET}: {desc} (Nv.{nivel})")
    else:
        print(Colors.YELLOW + "Aún no conoces ninguna palabra mágica." + Colors.RESET)

    # ------------------------------------------------------------------------
    # 2. SECCIÓN: CÁNTICOS REGISTRADOS
    # ------------------------------------------------------------------------
    if jugador.canticos_conocidos:
        print(Colors.GREEN + "\n✨ CÁNTICOS REGISTRADOS ✨" + Colors.RESET)
        for cantico, info in sorted(jugador.canticos_conocidos.items()):
            suficiente = jugador.mp >= info["mp_cost"]
            color = Colors.GREEN if suficiente else Colors.RED
            estado = "✔️" if suficiente else "❌"
            print(f"{color}{estado} {cantico} (MP: {info['mp_cost']}) - Daño: {info['dano']} | Tipo: {info['tipo']}{Colors.RESET}")
    else:
        print(Colors.YELLOW + "\nNo has registrado ningún cántico completo aún." + Colors.RESET)

    # ------------------------------------------------------------------------
    # 2. SECCIÓN: CÁNTICOS REDUCIDOS
    # ------------------------------------------------------------------------

    if jugador.canticos_reducidos:
        print(Colors.MAGENTA + "\n✨ CÁNTICOS REDUCIDOS (PERSONALES)" + Colors.RESET)
        for palabra, original in jugador.canticos_reducidos.items():
            print(f" {Colors.CYAN}{palabra}{Colors.RESET} → {original}")

    # ------------------------------------------------------------------------
    # 3. SECCIÓN: PALABRAS PENDIENTES
    # ------------------------------------------------------------------------
    if jugador.palabras_pendientes:
        print(Colors.MAGENTA + "\n⚠️ PALABRAS PENDIENTES" + Colors.RESET)
        for palabra, info in jugador.palabras_pendientes.items():
            print(f"{Colors.YELLOW}❓ {palabra}: {info['pista']} (Nv.{info['nivel']}){Colors.RESET}")

    # ------------------------------------------------------------------------
    # 4. SECCIÓN: BESTIARIO
    # ------------------------------------------------------------------------
    if jugador.bestiario:
        print(Colors.GREEN + "\n📖 B E S T I A R I O" + Colors.RESET)
        for nombre, info in jugador.bestiario.items():
            print(Colors.YELLOW + f"\n✦ {nombre}" + Colors.RESET)
            if info["debilidades"]:
                debilidades_str = ", ".join(info["debilidades"])
                print(f"  Debilidades: {debilidades_str}")
            else:
                print("  Debilidades: desconocidas")
            if info["tecnicas"]:
                tecnicas_str = ", ".join(info["tecnicas"])
                print(f"  Técnicas observadas: {tecnicas_str}")
            else:
                print("  Técnicas: ninguna")
    else:
        print(Colors.YELLOW + "\nNo has encontrado ningún enemigo aún." + Colors.RESET)

    print(Colors.CYAN + "=" * 60 + Colors.RESET)
    pausa()