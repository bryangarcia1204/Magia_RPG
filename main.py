# ============================================================================
# main.py - Punto de entrada principal del juego
# ============================================================================
# Este módulo contiene la función principal que inicia el juego, muestra la
# introducción, permite crear una nueva partida o cargar una existente,
# y ejecuta el bucle principal de la historia.
# ============================================================================

from utils import print_slow, Colors, pausa, limpiar_pantalla, mostrar_titulo
from models import Player
from story import StoryManager
from savegame import cargar_partida


def main():
    """
    Función principal del juego.
    
    Algoritmo:
        1. Limpia la pantalla y muestra el título del juego.
        2. Muestra la introducción narrativa.
        3. Pregunta al jugador si quiere nueva partida o cargar partida.
        4. Si carga partida, intenta cargar los datos. Si falla, inicia nueva.
        5. Si es nueva partida, pide el nombre del jugador y crea el personaje.
        6. Crea el gestor de historia y ejecuta el bucle de capítulos.
        7. Al terminar, muestra el mensaje de fin del juego.
    """
    limpiar_pantalla()
    mostrar_titulo("ACADEMIA MERIDIANA - EL LEGADO DEL MAGO CARMESÍ")

    # ------------------------------------------------------------------------
    # INTRODUCCIÓN NARRATIVA
    # ------------------------------------------------------------------------
    print_slow(Colors.YELLOW + "Bienvenido, joven aprendiz." + Colors.RESET)
    print_slow("Eres un nuevo alumno en la prestigiosa Academia Meridiana.")
    print_slow("Tu profesor es Kael, un hombre taciturno con un pasado militar que oculta cicatrices profundas.")
    print_slow("A través de sus lecciones, descubrirás la verdadera naturaleza de los cánticos y, quizás, su propia redención.")
    pausa()

    # ------------------------------------------------------------------------
    # SELECCIÓN DE NUEVA PARTIDA O CARGA
    # ------------------------------------------------------------------------
    print("1. Nueva partida")
    print("2. Cargar partida")
    try:
        opcion = input("Elige: ")
    except:
        opcion = "2"

    nombre = "Alumno"
    jugador = None
    gestor = None

    if opcion == "2":
        # Intentar cargar partida existente
        jugador = Player("Temp")  # Temporal, se sobreescribirá al cargar
        gestor = StoryManager(jugador)
        if cargar_partida(jugador, gestor):
            print_slow(f"Bienvenido de nuevo, {jugador.nombre}.")
            pausa()
        else:
            # Si falla la carga, iniciar nueva partida
            print_slow("No se pudo cargar. Comenzando nueva partida.")
            nombre = input(Colors.CYAN + "¿Cuál es tu nombre, alumno? > " + Colors.RESET).strip()
            if not nombre:
                nombre = "Alumno"
            jugador = Player(nombre)
            gestor = StoryManager(jugador)
    else:
        # Nueva partida
        nombre = input(Colors.CYAN + "¿Cuál es tu nombre, alumno? > " + Colors.RESET).strip()
        if not nombre:
            nombre = "Alumno"
        jugador = Player(nombre)
        gestor = StoryManager(jugador)

    # ------------------------------------------------------------------------
    # MENSAJE DE BIENVENIDA AL MUNDO DEL JUEGO
    # ------------------------------------------------------------------------
    print_slow(f"\nEl director te asigna al aula de Kael. '{nombre}, no esperes que sea un maestro fácil. Pero si logras entenderlo, te convertirás en un gran mago.'")
    pausa()

    # ------------------------------------------------------------------------
    # BUCLE PRINCIPAL DEL JUEGO (AVANZA POR CAPÍTULOS)
    # ------------------------------------------------------------------------
    while not gestor.finalizado:
        gestor.ejecutar_capitulo()

    # ------------------------------------------------------------------------
    # FIN DEL JUEGO
    # ------------------------------------------------------------------------
    print_slow(Colors.MAGENTA + "\n✨ Fin del juego. ✨" + Colors.RESET)
    print_slow("Desarrollado con pasión para explorar la magia de los cánticos.")


if __name__ == "__main__":
    main()