# ============================================================================
# story.py - Módulo de gestión de la historia y progresión del juego
# ============================================================================
# Este módulo contiene la clase StoryManager, que orquesta la narrativa del juego,
# gestiona los capítulos, episodios, eventos de paseo y aventura, así como las
# decisiones del jugador, misiones y combates.
# ============================================================================

import random
from utils import print_slow, Colors, pausa, limpiar_pantalla, mostrar_titulo, mostrar_grimorio
from data_loader import cargar_story, cargar_enemigos, cargar_events, cargar_json
from models import Player, Enemy, Ally
from combat import combate_con_aliados
from savegame import guardar_partida, cargar_partida


class StoryManager:
    """
    Clase principal que controla el flujo de la historia, los capítulos,
    episodios y eventos del juego.
    """

    def __init__(self, jugador:Player):
        """
        Inicializa el gestor de la historia con el jugador y carga todos los
        datos necesarios desde los archivos JSON.

        Args:
            jugador (Player): Instancia del jugador principal.
        """
        self.jugador = jugador
        self.story_data = cargar_story()          # Datos de la historia (capítulos, prólogos, etc.)
        self.enemies_data = cargar_enemigos()     # Datos de los enemigos
        self.events_data = cargar_events()        # Datos de eventos de pasear y aventura
        self.aliados_data = cargar_json("aliados.json")  # Datos de aliados predefinidos

        # Estado actual del progreso
        self.capitulo_actual = 0      # Índice del capítulo actual (0..N-1)
        self.episodio_actual = 0      # Índice del episodio actual dentro del capítulo
        self.dia = 1                  # Contador de días (para la ambientación)
        self.finalizado = False       # Bandera de final del juego
        self.en_epilogo = False       # Indica si estamos en el epílogo del capítulo

    # ========================================================================
    # FLUJO PRINCIPAL DE CAPÍTULOS Y EPISODIOS
    # ========================================================================

    def ejecutar_capitulo(self):
        """
        Ejecuta un capítulo completo: muestra el prólogo (si es el primer episodio),
        procesa cada episodio y finalmente el epílogo, luego avanza al siguiente capítulo.
        """
        capitulo = self.story_data["capitulos"][self.capitulo_actual]

        # Mostrar prólogo solo al iniciar el capítulo (primer episodio y no estamos en epílogo)
        if self.episodio_actual == 0 and not self.en_epilogo:
            self.mostrar_prologo(capitulo)

        # Si estamos en el epílogo, mostrarlo y avanzar de capítulo
        if self.en_epilogo:
            self.mostrar_epilogo(capitulo)
            self.avanzar_capitulo()
            return

        # Ejecutar el episodio actual
        episodio = capitulo["episodios"][self.episodio_actual]
        self.ejecutar_episodio(capitulo, episodio)

        # Avanzar al siguiente episodio o al epílogo si era el último
        self.episodio_actual += 1
        if self.episodio_actual >= len(capitulo["episodios"]):
            self.en_epilogo = True

    # ========================================================================
    # PRÓLOGO Y EPÍLOGO DE CAPÍTULO
    # ========================================================================

    def mostrar_prologo(self, capitulo):
        """
        Muestra el prólogo del capítulo, incluyendo la posibilidad de aprender
        nuevas palabras y obtener revelaciones.

        Args:
            capitulo (dict): Datos del capítulo actual.
        """
        prologo = capitulo.get("prologo")
        limpiar_pantalla()
        if prologo:
            mostrar_titulo(f"PRÓLOGO - Capítulo {capitulo['numero']}: {capitulo['titulo']}")
            print_slow(Colors.CYAN + "Kael te recibe con una mirada grave." + Colors.RESET)
            print_slow(prologo["texto"])

            # Aprender nuevas palabras
            if "palabra_nueva" in prologo:
                palabras = prologo["palabra_nueva"]
                if isinstance(palabras, str):
                    palabras = [palabras]
                for palabra in palabras:
                    if palabra not in self.jugador.palabras_conocidas:
                        from magic_system import MagicParser
                        parser = MagicParser(self.jugador.palabras_conocidas)
                        desc = parser.obtener_descripcion_palabra(palabra)
                        self.jugador.aprender_palabra(palabra, desc)

            # Revelación de la historia (aumenta comprensión)
            if "revelacion" in prologo:
                print_slow(Colors.MAGENTA + "(Kael parece ausente...)" + Colors.RESET)
                print_slow(prologo["revelacion"])
                self.jugador.comprension += 0.2

            pausa()
            guardar_partida(self.jugador, self)

    def mostrar_epilogo(self, capitulo):
        """
        Muestra el epílogo del capítulo, con posibles revelaciones y aumento
        de comprensión.

        Args:
            capitulo (dict): Datos del capítulo actual.
        """
        epilogo = capitulo.get("epilogo")
        limpiar_pantalla()
        if epilogo:
            mostrar_titulo(f"EPÍLOGO - Capítulo {capitulo['numero']}")
            print_slow(Colors.CYAN + "Kael se acerca al final del día." + Colors.RESET)
            print_slow(epilogo["texto"])

            if "revelacion" in epilogo:
                print_slow(Colors.MAGENTA + "(Una nueva verdad se revela)" + Colors.RESET)
                print_slow(epilogo["revelacion"])
                self.jugador.comprension += 0.3

            pausa()
            guardar_partida(self.jugador, self)

    # ========================================================================
    # EJECUCIÓN DE UN EPISODIO
    # ========================================================================

    def ejecutar_episodio(self, capitulo, episodio):
        """
        Ejecuta un episodio: muestra su descripción y permite al jugador realizar
        actividades libres hasta que complete el evento obligatorio.

        Args:
            capitulo (dict): Datos del capítulo (contexto).
            episodio (dict): Datos del episodio actual.
        """
        limpiar_pantalla()
        mostrar_titulo(f"Episodio {self.episodio_actual+1}: {episodio['nombre']}")
        print_slow(Colors.CYAN + episodio.get("descripcion", "") + Colors.RESET)
        pausa()

        evento_completado = False
        while not evento_completado:
            self.mostrar_menu_actividades()
            opcion = input(Colors.CYAN + "Elige: " + Colors.RESET).strip()

            # Opciones del menú de actividades
            if opcion == "1":
                self.ir_a_clases(capitulo)
            elif opcion == "2":
                self.pasear_escuela()
            elif opcion == "3":
                self.salir_aventura()
            elif opcion == "4":
                mostrar_grimorio(self.jugador)
            elif opcion == "5":
                guardar_partida(self.jugador, self)
                print_slow("Juego guardado.")
                pausa()
            elif opcion == "6":
                if cargar_partida(self.jugador, self):
                    pausa()
                    return   # Reinicia el flujo después de cargar
            elif opcion == "7":
                # Realizar el evento obligatorio del episodio
                evento_completado = self.realizar_evento_obligatorio(episodio)
                if evento_completado:
                    # Aplicar recompensas del episodio
                    recompensa = episodio.get("recompensa", {})
                    if "exp" in recompensa:
                        self.jugador.exp += recompensa["exp"]
                        print_slow(Colors.GREEN + f"Ganas {recompensa['exp']} de experiencia." + Colors.RESET)
                    if "palabra" in recompensa:
                        self.jugador.aprender_palabra(recompensa["palabra"], "Recompensa de episodio")
                    if "objeto" in recompensa:
                        self.jugador.inventario.append(recompensa["objeto"])
                        print_slow(Colors.GREEN + f"Obtienes {recompensa['objeto']}." + Colors.RESET)
                    if "comprension" in recompensa:
                        self.jugador.comprension += recompensa["comprension"]
                    while self.jugador.subir_nivel():
                        pass
                    break
            elif opcion == "8":
                # Gestionar equipo de aliados (opción adicional)
                self.jugador.gestionar_equipo()
                pausa()
            elif opcion == "9" and self.jugador.nivel == 10 or self.jugador.nivel == 20 or self.jugador.nivel == 30:
                self.crear_cantico_reducido()
            else:
                print_slow("Opción inválida.")
                pausa()

    # ========================================================================
    # MENÚ DE ACTIVIDADES
    # ========================================================================

    def mostrar_menu_actividades(self):
        """
        Muestra el menú de actividades libres que puede realizar el jugador
        antes de completar el evento principal del episodio.
        """
        limpiar_pantalla()
        print_slow(f"\n{Colors.YELLOW}=== DÍA {self.dia} - Actividades libres ===")
        print("1. Ir a clases (historia principal)")
        print("2. Pasear por la escuela (eventos aleatorios)")
        print("3. Salir de aventura (explorar y combatir)")
        print("4. Consultar Grimorio")
        print("5. Guardar partida")
        print("6. Cargar partida")
        print("7. Avanzar al evento principal del episodio")
        print("8. Gestionar equipo (seleccionar aliados para el combate)")
        if self.jugador.nivel == 10 or self.jugador.nivel == 20 or self.jugador.nivel == 30:
            print("9. Crear cántico reducido (palabra personalizada)")
        print(Colors.RESET)

    # ========================================================================
    # CLASES CON KAEL (APRENDIZAJE, REPASO, ETC.)
    # ========================================================================

    def ir_a_clases(self, capitulo):
        """
        Permite al jugador interactuar con Kael para aprender palabras pendientes,
        repasar cánticos, preguntar sobre su pasado o enseñar palabras a aliados.

        Args:
            capitulo (dict): Datos del capítulo (contexto, no se usa directamente).
        """
        limpiar_pantalla()
        mostrar_titulo("CLASE CON KAEL")
        print_slow("Kael está en la pizarra. '¿Qué necesitas?'")
        print_slow("Opciones:")
        print("1. Pedir explicación de una palabra pendiente")
        print("2. Repasar cánticos (recupera MP)")
        print("3. Preguntar sobre su pasado (si hay suficiente comprensión)")
        print("4. Enseñar una palabra a un aliado permanente")
        print("5. Salir de clase")

        opcion = input("Elige: ")

        if opcion == "1":
            # Explicar una palabra pendiente
            if not self.jugador.palabras_pendientes:
                print_slow("Kael asiente: 'No tienes dudas.'")
            else:
                print_slow("Palabras pendientes:")
                items = list(self.jugador.palabras_pendientes.items())
                for i, (palabra, info) in enumerate(items, 1):
                    print(f"{i}. {palabra} - {info['pista']} (Nv.{info['nivel']})")

                selec = input("¿Cuál quieres que te explique? (número o nombre): ").strip()
                palabra_elegida = None
                if selec.isdigit():
                    idx = int(selec) - 1
                    if 0 <= idx < len(items):
                        palabra_elegida = items[idx][0]
                else:
                    if selec in self.jugador.palabras_pendientes:
                        palabra_elegida = selec

                if palabra_elegida:
                    from magic_system import MagicParser
                    parser = MagicParser(self.jugador.palabras_conocidas)
                    desc = parser.obtener_descripcion_palabra(palabra_elegida)
                    self.jugador.aprender_palabra(palabra_elegida, desc)
                    print_slow(Colors.GREEN + f"Kael te explica: '{palabra_elegida}' significa {desc}. ¡Ahora lo entiendes!" + Colors.RESET)
                else:
                    print_slow("Kael te mira confundido. 'No entiendo a qué te refieres.'")

        elif opcion == "2":
            # Repasar cánticos: recuperar MP
            recuperacion = random.randint(10, 20)
            self.jugador.mp = min(self.jugador.max_mp, self.jugador.mp + recuperacion)
            print_slow(f"Repasas los cánticos en voz baja. La energía mágica fluye y recuperas {recuperacion} MP.")

        elif opcion == "3":
            # Preguntar sobre el pasado de Kael (requiere comprensión)
            if self.jugador.comprension >= 2.0:
                print_slow("Kael suspira profundamente. 'Muy bien... has ganado el derecho a saber.'")
                print_slow("'Fui el Mago Carmesí, un ejecutor de la corte imperial. Un día me ordenaron quemar una aldea entera con niños incluidos.'")
                print_slow("'Me negué. Me llamaron traidor, me expulsaron. Lyra me encontró bebiendo en una taberna y me obligó a venir aquí.'")
                print_slow("'Quizás ella tenía razón. Enseñar me ha dado una razón para seguir.'")
                self.jugador.comprension += 0.5
                self.jugador.eventos_canon_vistos.add("pasado_kael")
            else:
                print_slow("Kael niega con la cabeza. 'Aún no es momento. Concéntrate en la magia, alumno.'")

        elif opcion == "4":
            # Enseñar una palabra a un aliado permanente
            if not self.jugador.aliados_disponibles:
                print_slow("No tienes aliados permanentes.")
            else:
                print("Elige un aliado:")
                for i, a in enumerate(self.jugador.aliados_disponibles, 1):
                    print(f"{i+1}. {a.nombre}")
                idx = int(input("Número: ")) - 1
                if 0 <= idx < len(self.jugador.aliados_disponibles):
                    aliado = self.jugador.aliados_disponibles[idx]
                    palabra = input("¿Qué palabra quieres enseñarle? ").strip().lower()
                    if palabra:
                        aliado.aprender_palabra(palabra)
                    else:
                        print_slow("No escribiste ninguna palabra.")
                else:
                    print_slow("Aliado no válido.")

        else:
            print_slow("Sales del aula. Kael te mira con una leve sonrisa.")

        pausa()
        guardar_partida(self.jugador, self)

    # ========================================================================
    # PASEAR POR LA ESCUELA (EVENTOS ALEATORIOS)
    # ========================================================================

    def pasear_escuela(self):
        """
        Genera un evento aleatorio al pasear por la academia. Puede ser
        normal, extraño o canónico (raro). Los eventos pueden incluir misiones,
        diálogos con decisiones, combates o recompensas.
        """
        limpiar_pantalla()
        mostrar_titulo("PASEANDO POR LA ACADEMIA")

        # Elegir rareza del evento
        rand = random.random()
        if rand < 0.2:
            rareza = "canon"
        elif rand < 0.5:
            rareza = "extraño"
        else:
            rareza = "normal"

        eventos_posibles = [e for e in self.events_data["pasear"] if e.get("rareza") == rareza]
        if not eventos_posibles:
            eventos_posibles = self.events_data["pasear"]

        evento = random.choice(eventos_posibles)
        print_slow(evento["texto"])

        # Procesar misiones con subeventos
        if "tipo" in evento and evento["tipo"] == "mision" and "subeventos" in evento:
            self.procesar_mision_pasear(evento)

        # Aplicar efectos directos del evento
        if "efecto" in evento:
            self.aplicar_efecto_evento(evento["efecto"])

        # Mostrar diálogo adicional
        if "dialogo" in evento:
            print_slow(Colors.CYAN + evento["dialogo"] + Colors.RESET)

        # Si el evento tiene opciones de decisión, procesarlas
        if "opciones" in evento:
            self.procesar_opciones_evento(evento["opciones"])

        # Si el evento es un combate directo
        if "tipo" in evento and evento["tipo"] == "combate" and "enemigo" in evento:
            enemigo = Enemy(self.enemies_data[evento["enemigo"]])
            # Usar el equipo actual del jugador (sin aliados temporales)
            resultado = combate_con_aliados(self.jugador, [], [enemigo])
            if resultado != "derrota" and "recompensa" in evento:
                recomp = evento["recompensa"]
                if "palabra" in recomp:
                    self.jugador.aprender_palabra(recomp["palabra"], "Recompensa de evento")
                if "exp" in recomp:
                    self.jugador.exp += recomp["exp"]
            if "dialogo_al_ganar" in evento:
                print_slow(Colors.GREEN + evento["dialogo_al_ganar"] + Colors.RESET)

        pausa()
        guardar_partida(self.jugador, self)

    # ========================================================================
    # SALIR DE AVENTURA (EXPLORAR ZONAS EXTERIORES)
    # ========================================================================

    def salir_aventura(self):
        """
        Permite al jugador explorar una zona exterior aleatoria (aventura),
        con posibilidad de combates y eventos especiales. Algunas zonas pueden
        tener requisitos de nivel o comprensión.
        """
        limpiar_pantalla()
        mostrar_titulo("AVENTURA EXTERIOR")

        zonas = self.events_data["aventura"]
        zonas_validas = []
        for z in zonas:
            if "requisito_nivel" in z and self.jugador.nivel < z["requisito_nivel"]:
                continue
            if "requisito_comprension" in z and self.jugador.comprension < z["requisito_comprension"]:
                continue
            zonas_validas.append(z)

        if not zonas_validas:
            zonas_validas = zonas

        zona = random.choice(zonas_validas)
        print_slow(f"Sales hacia {zona['nombre']}. {zona.get('descripcion', '')}")

        # Combate aleatorio en la zona (si tiene enemigos)
        if "enemigos" in zona and random.random() < 0.7:
            num_enemigos = random.choice([1, 1, 2])
            enemigos_data = random.choices(zona["enemigos"], k=num_enemigos)
            enemigos = [Enemy(self.enemies_data[ed]) for ed in enemigos_data]
            print_slow(f"¡Te encuentras con {len(enemigos)} enemigo(s)!")

            # Usar el equipo actual del jugador (sin aliados temporales)
            resultado = combate_con_aliados(self.jugador, [], enemigos)
            if resultado == "derrota":
                pausa()
                guardar_partida(self.jugador, self)
                return

        # Evento especial de la zona
        if "evento_especial" in zona and random.random() < 0.5:
            evento = zona["evento_especial"]
            print_slow(evento["texto"])

            if "dialogo" in evento:
                print_slow(Colors.CYAN + evento["dialogo"] + Colors.RESET)

            if "opciones" in evento:
                self.procesar_opciones_evento(evento["opciones"])

            if "combate" in evento:
                enemigos_combate = [Enemy(self.enemies_data[eid]) for eid in evento["combate"]["enemigos"]]
                resultado = combate_con_aliados(self.jugador, [], enemigos_combate)
                if resultado != "derrota" and "recompensa" in evento["combate"]:
                    recomp = evento["combate"]["recompensa"]
                    if "palabra" in recomp:
                        self.jugador.aprender_palabra(recomp["palabra"], "Recompensa de combate")
                    if "exp" in recomp:
                        self.jugador.exp += recomp["exp"]

            # Registrar palabras desconocidas encontradas
            if "palabra" in evento:
                nivel_req = evento.get("requiere_nivel", 1)
                mp_req = evento.get("requiere_mp", 0)
                if isinstance(evento["palabra"], list):
                    for p in evento["palabra"]:
                        self.jugador.registrar_palabra_pendiente(p, "Encontrada en aventura", nivel_req, mp_req)
                else:
                    self.jugador.registrar_palabra_pendiente(evento["palabra"], "Encontrada en aventura", nivel_req, mp_req)

            if "comprension" in evento:
                self.jugador.comprension += evento["comprension"]

            # Reclutar aliado permanente si está indicado
            if "recompensa" in evento and "aliado_permanente" in evento["recompensa"]:
                nombre_aliado = evento["recompensa"]["aliado_permanente"]
                if nombre_aliado in self.aliados_data:
                    nuevo_aliado = Ally(self.aliados_data[nombre_aliado])
                    self.jugador.añadir_aliado_permanente(nuevo_aliado)

        # Bonus de experiencia por completar la zona
        if "exp_bonus" in zona:
            self.jugador.exp += zona["exp_bonus"]
            print_slow(f"Experiencia adicional: +{zona['exp_bonus']}.")

        while self.jugador.subir_nivel():
            pass
        pausa()
        guardar_partida(self.jugador, self)

    # ========================================================================
    # PROCESAMIENTO DE EFECTOS Y OPCIONES DE EVENTOS
    # ========================================================================

    def aplicar_efecto_evento(self, efecto):
        """
        Aplica los efectos de un evento (pociones, comprensión, revelaciones,
        palabras desconocidas, objetos, etc.).

        Args:
            efecto (dict): Diccionario con los efectos a aplicar.
        """
        if "mp_pocion" in efecto:
            self.jugador.inventario.append("pocion_mp")
            print_slow("Has recibido una poción de MP.")
        if "comprension" in efecto:
            self.jugador.comprension += efecto["comprension"]
            print_slow(f"Tu comprensión aumenta en {efecto['comprension']}.")
        if "revelacion" in efecto:
            self.jugador.eventos_canon_vistos.add(efecto["revelacion"])
            print_slow(Colors.MAGENTA + "Has descubierto un secreto importante." + Colors.RESET)
        if "palabra_desconocida" in efecto:
            palabra = efecto["palabra_desconocida"]
            nivel_req = efecto.get("requiere_nivel", 1)
            mp_req = efecto.get("requiere_mp", 0)
            self.jugador.registrar_palabra_pendiente(palabra, "Oída en un evento", nivel_req, mp_req)
        if "palabra_desconocida2" in efecto:
            palabra2 = efecto["palabra_desconocida2"]
            nivel_req2 = efecto.get("requiere_nivel2", 1)
            mp_req2 = efecto.get("requiere_mp2", 0)
            self.jugador.registrar_palabra_pendiente(palabra2, "Oída en un evento", nivel_req2, mp_req2)
        if "objeto" in efecto:
            self.jugador.inventario.append(efecto["objeto"])
            print_slow(f"Obtienes {efecto['objeto']}.")

    def procesar_opciones_evento(self, opciones):
        """
        Procesa un conjunto de opciones de decisión (elección del jugador)
        y aplica los efectos correspondientes.

        Args:
            opciones (list): Lista de diccionarios con opciones (texto, efecto, resultado, etc.).
        """
        for i, op in enumerate(opciones, 1):
            print(f"{i}. {op['texto']}")

        eleccion = input("Elige: ")
        try:
            idx = int(eleccion) - 1
            opcion = opciones[idx]
            print_slow(Colors.MAGENTA + opcion["resultado"] + Colors.RESET)

            if "efecto" in opcion:
                if opcion["efecto"] == "aprender_palabra":
                    palabra = opcion.get("palabra")
                    if palabra:
                        self.jugador.aprender_palabra(palabra, "Aprendida por decisión")
                elif opcion["efecto"] == "comprension":
                    self.jugador.comprension += opcion.get("valor", 0)
                elif opcion["efecto"] == "mejorar_arma":
                    elemento = opcion.get("elemento")
                    dano_extra = opcion.get("dano_extra", 0)
                    self.jugador.arma["dano_base"] += dano_extra
                    self.jugador.arma["elemento"] = elemento
                    print_slow(Colors.GREEN + f"Tu arma ahora tiene daño elemental de {elemento}." + Colors.RESET)
                elif opcion["efecto"] == "objeto_pocion":
                    pocion = opcion.get("pocion")
                    if pocion:
                        self.jugador.inventario.append(pocion)
                        print_slow(f"Recibes {pocion}.")
                elif opcion["efecto"] == "intercambiar_palabra":
                    dar = opcion.get("dar")
                    recibir = opcion.get("recibir")
                    if dar and dar in self.jugador.palabras_conocidas:
                        self.jugador.palabras_conocidas.remove(dar)
                        self.jugador.aprender_palabra(recibir, f"Recibida por intercambio")
                    elif recibir:
                        self.jugador.aprender_palabra(recibir, f"Recibida por intercambio")
                elif opcion["efecto"] == "aliado_permanente":
                    nombre_aliado = opcion.get("aliado")
                    if nombre_aliado and nombre_aliado in self.aliados_data:
                        nuevo_aliado = Ally(self.aliados_data[nombre_aliado])
                        self.jugador.añadir_aliado_permanente(nuevo_aliado)
        except (ValueError, IndexError):
            print_slow("Opción no válida.")

    def procesar_mision_pasear(self, evento):
        """
        Procesa una misión con subeventos (típica de eventos de pasear).

        Args:
            evento (dict): Evento que contiene la lista de subeventos.
        """
        subeventos = evento.get("subeventos", [])
        for sub in subeventos:
            print_slow(f"{sub['lugar']}: {sub['texto']}")
            pausa()

        if "recompensa" in evento:
            recomp = evento.get("recompensa", {})
            if "exp" in recomp:
                self.jugador.exp += recomp["exp"]
            if "oro" in recomp:
                self.jugador.inventario.append(f"{recomp['oro']} monedas de oro")
        if "efecto" in evento:
            self.aplicar_efecto_evento(evento["efecto"])

    # ========================================================================
    # PROCESAMIENTO DE EVENTOS OBLIGATORIOS DE EPISODIO
    # ========================================================================

    def realizar_evento_obligatorio(self, episodio):
        """
        Ejecuta el evento obligatorio de un episodio (combate, diálogo, decisión,
        misión, torneo, etc.) según su tipo.

        Args:
            episodio (dict): Datos del episodio (contiene 'tipo' y 'evento_obligatorio').

        Returns:
            bool: True si el evento se completó con éxito, False si fracasó.
        """
        tipo = episodio.get("tipo")
        evento = episodio.get("evento_obligatorio")

        if not evento:
            print_slow("Evento no definido. Se completa automáticamente.")
            return True

        tipo_evento = evento.get("tipo")

        # --------------------------------------------------------------------
        # Diálogo con decisión
        # --------------------------------------------------------------------
        if tipo_evento == "dialogo_con_decision":
            return self.procesar_dialogo_con_decision(evento)

        # --------------------------------------------------------------------
        # Diálogo simple
        # --------------------------------------------------------------------
        elif tipo_evento == "dialogo":
            print_slow(Colors.CYAN + evento.get("texto", "") + Colors.RESET)
            if "recompensa" in evento:
                recomp = evento["recompensa"]
                if "palabra" in recomp:
                    self.jugador.aprender_palabra(recomp["palabra"], "Recompensa de diálogo")
            pausa()
            return True

        # --------------------------------------------------------------------
        # Combate individual
        # --------------------------------------------------------------------
        elif tipo_evento == "combate":
            enemigo_id = evento["enemigo_id"]
            enemigo_data = self.enemies_data[enemigo_id]
            enemigo = Enemy(enemigo_data)

            if "dialogo_inicio" in evento:
                print_slow(Colors.RED + evento["dialogo_inicio"] + Colors.RESET)

            # Usar el equipo actual del jugador (sin aliados temporales)
            resultado = combate_con_aliados(self.jugador, [], [enemigo])

            if resultado == "derrota":
                print_slow("Has perdido. El episodio no avanza.")
                return False

            if "dialogo_victoria" in evento:
                print_slow(Colors.GREEN + evento["dialogo_victoria"] + Colors.RESET)
            return True

        # --------------------------------------------------------------------
        # Combate contra múltiples enemigos
        # --------------------------------------------------------------------
        elif tipo_evento == "combate_multiples":
            enemigos = [Enemy(self.enemies_data[eid]) for eid in evento["enemigos"]]
            if "dialogo_inicio" in evento:
                print_slow(Colors.RED + evento["dialogo_inicio"] + Colors.RESET)

            resultado = combate_con_aliados(self.jugador, [], enemigos)
            if resultado == "derrota":
                return False

            if "dialogo_victoria" in evento:
                print_slow(Colors.GREEN + evento["dialogo_victoria"] + Colors.RESET)
            return True

        # --------------------------------------------------------------------
        # Combate por oleadas
        # --------------------------------------------------------------------
        elif tipo_evento == "combate_oleadas":
            for oleada in evento["oleadas"]:
                enemigos = [Enemy(self.enemies_data[eid]) for eid in oleada["enemigos"]]
                resultado = combate_con_aliados(self.jugador, [], enemigos)
                if resultado == "derrota":
                    return False
            return True

        # --------------------------------------------------------------------
        # Combate con condición especial (ej. usar hechizo antes del turno 3)
        # --------------------------------------------------------------------
        elif tipo_evento == "combate_con_condicion":
            enemigo_id = evento["enemigo_id"]
            enemigo = Enemy(self.enemies_data[enemigo_id])
            print_slow(Colors.RED + evento.get("dialogo_inicio", "¡Pelea!") + Colors.RESET)

            resultado = combate_con_aliados(self.jugador, [], [enemigo])
            if resultado == "derrota":
                print_slow(evento.get("dialogo_fallo", "Has fallado."))
                return False
            else:
                print_slow(evento.get("dialogo_exito", "¡Victoria!"))
                return True

        # --------------------------------------------------------------------
        # Combate secuencial (torneo)
        # --------------------------------------------------------------------
        elif tipo_evento == "combate_secuencial":
            rondas = evento.get("rondas", [])
            for ronda in rondas:
                enemigo = Enemy(self.enemies_data[ronda["enemigo"]])
                print_slow(Colors.RED + f"Ronda: {enemigo.nombre}" + Colors.RESET)
                resultado = combate_con_aliados(self.jugador, [], [enemigo])
                if resultado == "derrota":
                    return False
            return True

        # --------------------------------------------------------------------
        # Búsqueda de objetos (reunir ingredientes)
        # --------------------------------------------------------------------
        elif tipo_evento == "busqueda":
            print_slow(Colors.YELLOW + "Misión de búsqueda activada." + Colors.RESET)
            ingredientes = episodio.get("ingredientes", [])
            for ing in ingredientes:
                print_slow(f"- Buscar: {ing}")

            exito = random.random() < 0.7
            if exito:
                print_slow(Colors.GREEN + "¡Encontraste los ingredientes!" + Colors.RESET)
                if "invocacion" in episodio.get("recompensa", {}):
                    print_slow(Colors.CYAN + f"Has desbloqueado la invocación de {episodio['recompensa']['invocacion']}." + Colors.RESET)
                return True
            else:
                print_slow(Colors.RED + "No encontraste todo. Sigue buscando." + Colors.RESET)
                return False

        # --------------------------------------------------------------------
        # Si el episodio es de tipo 'mision' con objetivos específicos
        # --------------------------------------------------------------------
        else:
            if tipo == "mision":
                if episodio.get("objetivo") == "usar_cantico":
                    cantico_requerido = episodio.get("cantico_requerido")
                    if cantico_requerido in self.jugador.palabras_conocidas:
                        print_slow(Colors.GREEN + f"Usas '{cantico_requerido}' correctamente." + Colors.RESET)
                        return True
                    else:
                        print_slow(Colors.RED + f"No conoces '{cantico_requerido}'. No puedes completar la misión." + Colors.RESET)
                        return False

                elif episodio.get("objetivo") == "leer_libro":
                    print_slow("Lees el libro con atención...")
                    pausa()
                    return True

                elif episodio.get("objetivo") == "encontrar_inscripcion":
                    pistas = episodio.get("pistas", [])
                    for pista in pistas:
                        print_slow(f"- {pista}")
                    pausa()
                    exito = random.random() < 0.6
                    if exito:
                        print_slow(Colors.GREEN + "¡Encuentras la inscripción!" + Colors.RESET)
                        return True
                    else:
                        print_slow(Colors.RED + "No encuentras nada. Sigue investigando." + Colors.RESET)
                        return False

                elif episodio.get("objetivo") == "reunir_ingredientes":
                    ingredientes = episodio.get("ingredientes", [])
                    for ing in ingredientes:
                        print_slow(f"- Buscar: {ing}")
                    exito = random.random() < 0.5
                    if exito:
                        print_slow(Colors.GREEN + "¡Reuniste todos los ingredientes!" + Colors.RESET)
                        return True
                    else:
                        print_slow(Colors.RED + "Te falta algún ingrediente. Sigue buscando." + Colors.RESET)
                        return False

            elif tipo == "decision":
                return self.procesar_dialogo_con_decision(evento)

            elif tipo == "torneo":
                return self.realizar_evento_obligatorio({"tipo": "combate_secuencial", "rondas": episodio.get("rondas", [])})

        print_slow(f"Tipo de evento '{tipo_evento}' no implementado. Se asume éxito.")
        return True

    # ========================================================================
    # PROCESAMIENTO DE DIÁLOGOS CON DECISIÓN
    # ========================================================================

    def procesar_dialogo_con_decision(self, dialogo_data):
        """
        Procesa un diálogo con opciones de decisión, aplicando efectos según
        la elección del jugador (aprender palabras, cambiar comprensión,
        mejorar arma, etc.).

        Args:
            dialogo_data (dict): Datos del diálogo (texto, opciones).

        Returns:
            bool: Siempre True (el diálogo siempre se completa).
        """
        print_slow(Colors.CYAN + dialogo_data["texto"] + Colors.RESET)
        for i, opcion in enumerate(dialogo_data["opciones"], 1):
            print(f"{i}. {opcion['texto']}")

        eleccion = input("Elige: ")
        try:
            idx = int(eleccion) - 1
            opcion_elegida = dialogo_data["opciones"][idx]
        except (ValueError, IndexError):
            opcion_elegida = dialogo_data["opciones"][0]

        print_slow(Colors.MAGENTA + opcion_elegida["resultado"] + Colors.RESET)
        efecto = opcion_elegida.get("efecto")

        # Aplicar efecto según el tipo
        if efecto == "aprender_palabra_avanzada":
            palabra = opcion_elegida.get("palabra")
            if palabra and palabra not in self.jugador.palabras_conocidas:
                self.jugador.aprender_palabra(palabra, "Aprendida por decisión")

        elif efecto == "aumentar_comprension":
            self.jugador.comprension += opcion_elegida.get("valor", 0)

        elif efecto == "aprender_palabra":
            palabra = opcion_elegida.get("palabra")
            if palabra:
                self.jugador.aprender_palabra(palabra, "Aprendida por decisión")

        elif efecto == "mejorar_arma":
            elemento = opcion_elegida.get("elemento")
            dano_extra = opcion_elegida.get("dano_extra", 0)
            self.jugador.arma["dano_base"] += dano_extra
            self.jugador.arma["elemento"] = elemento
            print_slow(Colors.GREEN + f"Tu arma ahora tiene daño elemental de {elemento}." + Colors.RESET)

        elif efecto == "salvar_lyra":
            self.jugador.eventos_canon_vistos.add("lyra_salvada")
            self.jugador.mp = 0
            print_slow(Colors.RED + "Te quedas sin MP." + Colors.RESET)

        elif efecto == "lyra_muere":
            self.jugador.eventos_canon_vistos.add("lyra_muerta")
            self.jugador.comprension += 1

        elif efecto == "intercambiar_palabra":
            dar = opcion_elegida.get("dar")
            recibir = opcion_elegida.get("recibir")
            if dar and dar in self.jugador.palabras_conocidas:
                self.jugador.palabras_conocidas.remove(dar)
                self.jugador.aprender_palabra(recibir, f"Recibida por intercambio")
            elif recibir:
                self.jugador.aprender_palabra(recibir, f"Recibida por intercambio")

        elif efecto == "recibir_info_completa":
            self.jugador.eventos_canon_vistos.add("info_orden_completa")

        elif efecto == "perder_info":
            self.jugador.eventos_canon_vistos.add("sin_info_orden")

        elif efecto == "final_heroico":
            self.jugador.eventos_canon_vistos.add("final_heroico")

        elif efecto == "final_sacrificio_propio":
            self.jugador.eventos_canon_vistos.add("final_sacrificio")

        elif efecto == "final_redencion":
            self.jugador.eventos_canon_vistos.add("final_redencion")

        pausa()
        return True
    
    def crear_cantico_reducido(self):
        mostrar_titulo("CREAR CÁNTICO REDUCIDO")
        print_slow("Puedes crear una palabra mágica personalizada que represente un cántico completo.")
        print_slow("La palabra debe ser única (solo letras) y el cántico debe ser válido.")
        palabra = input("Ingresa la palabra reducida (ej. 'luxerum'): ").strip().lower()
        if not palabra:
            print_slow("Palabra vacía.")
            return
        cantico = input("Ingresa el cántico completo que representará (ej. 'lux dual umbra maximus clipeus'): ").strip().lower()
        if not cantico:
            print_slow("Cántico vacío.")
            return
        self.jugador.crear_cantico_reducido(palabra, cantico)
        pausa()

    # ========================================================================
    # AVANCE DE CAPÍTULO Y FINAL DE JUEGO
    # ========================================================================

    def avanzar_capitulo(self):
        """
        Incrementa el índice del capítulo, resetea el contador de episodios,
        reinicia la bandera de epílogo y aumenta el contador de días.
        Si no quedan capítulos, llama al final de la historia.
        """
        self.capitulo_actual += 1
        self.episodio_actual = 0
        self.en_epilogo = False
        self.dia += 1

        if self.capitulo_actual >= len(self.story_data["capitulos"]):
            self.final_historia()
            self.finalizado = True
        else:
            guardar_partida(self.jugador, self)

    def final_historia(self):
        """
        Muestra el epílogo final del juego, determinando el tipo de final
        según la comprensión del jugador y los eventos canónicos vistos.
        """
        limpiar_pantalla()
        mostrar_titulo("EPÍLOGO - FINALES")

        if self.jugador.comprension >= 5.0 and "pasado_kael" in self.jugador.eventos_canon_vistos:
            print_slow(Colors.GREEN + "✨ FINAL VERDADERO ✨")
            print_slow("Kael te abraza frente a toda la academia. 'Gracias por devolverme la esperanza. Eres mi mejor alumno.'")
            print_slow("Te conviertes en profesor asistente y juntos reforman el sistema educativo. La magia ahora es para construir, no para destruir.")
            print_slow("Lyra, desde el más allá, sonríe.")

        elif self.jugador.comprension >= 4.0:
            print_slow(Colors.YELLOW + "FINAL BUENO")
            print_slow("Kael te otorga un diploma de honor. Sigues siendo su alumno favorito, pero su pasado aún le pesa. Aun así, hay esperanza.")

        elif self.jugador.comprension >= 2.0:
            print_slow(Colors.BLUE + "FINAL NEUTRAL")
            print_slow("Apruebas el curso, pero Kael se mantiene distante. No lograste conectar con él emocionalmente. La academia sigue igual.")

        else:
            print_slow(Colors.RED + "FINAL MALO")
            print_slow("No prestaste atención a las clases. Kael te reprueba y abandonas la magia para siempre. El ciclo de dolor continúa.")

        print_slow("\nGracias por jugar. Que los cánticos te guíen siempre.")
        guardar_partida(self.jugador, self)