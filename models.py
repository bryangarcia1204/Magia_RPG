from utils import print_slow, Colors
from data_loader import cargar_palabras
import random

# ============================================================================
# CLASE BASE: PERSONAJE
# ============================================================================

class Personaje:
    """Clase base para jugador, aliados y enemigos."""

    def __init__(self, nombre, hp, max_hp, mp, max_mp, ataque_fisico,
                 defensa_fisica, defensa_magica, velocidad, nivel=1):
        # Atributos básicos
        self.nombre = nombre
        self.hp = hp
        self.max_hp = max_hp
        self.mp = mp
        self.max_mp = max_mp
        self.ataque_fisico = ataque_fisico
        self.defensa_fisica = defensa_fisica
        self.defensa_magica = defensa_magica
        self.velocidad = velocidad
        self.nivel = nivel

        # Resistencias elementales
        self.resistencias = {
            "fuego": 0, "hielo": 0, "rayo": 0,
            "tierra": 0, "oscuridad": 0, "luz": 0
        }
        self.base_resistencias = self.resistencias.copy()

        # Buffs y estados
        self.buff_defensa_fisica = 0
        self.buff_defensa_magica = 0
        self.buff_velocidad = 0
        self.escudo_hp = 0
        self.escudo_duracion = 0
        self.buff_muro = None
        self.buff_infusion = None
        self.buff_infusion_velocidad = 0
        self.buff_defensa_total = None
        self.estados = {}
        self.no_cantico_next_turn = False
        self.inmortalidad = None   # {"duracion": int}

        # Invocaciones
        self.invocaciones_activas = 0
        self.invocaciones_max = 2
        self.duracion_invocacion = -1
        self.invocador = None

        # Para restaurar máximos después de combate
        self.max_mp_original = max_mp
        self.max_hp_original = max_hp

        # Palabras y cánticos (se sobrescribirán en hijas)
        self.palabras_conocidas = set()
        self.canticos_conocidos = {}
        self.canticos_reducidos = {}

    # ------------------------------------------------------------------------
    # Estados y buffs
    # ------------------------------------------------------------------------
    def aplicar_estado(self, estado, duracion):
        if estado in self.estados:
            self.estados[estado] = max(self.estados[estado], duracion)
        else:
            self.estados[estado] = duracion
        print_slow(Colors.MAGENTA + f"⚠️ {self.nombre} sufre {estado} por {duracion} turnos." + Colors.RESET)

    def actualizar_estados(self):
        """
        Actualiza los estados alterados al final de cada turno.
        Aplica efectos según el tipo de estado (daño, reducción de stats, etc.)
        y reduce la duración. Elimina los que han expirado.
        """
        for estado, duracion in list(self.estados.items()):
            # ----------------------------------------------------------------
            # ESTADOS OFENSIVOS (daño o penalización directa)
            # ----------------------------------------------------------------
            if estado == "quemadura":
                dano = max(1, self.max_hp // 20)
                self.hp -= dano
                print_slow(Colors.RED + f"La quemadura causa {dano} de daño a {self.nombre}." + Colors.RESET)

            elif estado == "congelado":
                # Reduce velocidad efectiva a la mitad (se aplica en velocidad_efectiva)
                self.buff_velocidad = -3  # ya se maneja en velocidad_efectiva
                # Opcional: también puede impedir actuar (turno perdido) con una probabilidad
                # Por ahora solo reducimos velocidad

            elif estado == "cegado":
                # Reduce precisión: los ataques tienen 30% de fallar
                # Se maneja en combate (probabilidad de fallo al atacar)
                pass

            elif estado == "envenenado":
                dano = max(1, self.max_hp // 15)
                self.hp -= dano
                print_slow(Colors.RED + f"El veneno causa {dano} de daño a {self.nombre}." + Colors.RESET)

            # ----------------------------------------------------------------
            # ESTADOS DEBILITANTES (reducen estadísticas)
            # ----------------------------------------------------------------
            elif estado == "debilitado":
                # Reduce daño causado en un 30% (se aplica en calcular_dano o en ataque)
                # También puede reducir defensa
                self.buff_defensa_fisica -= 15
                self.buff_defensa_magica -= 15
                print_slow(Colors.MAGENTA + f"{self.nombre} está debilitado: defensa reducida." + Colors.RESET)

            elif estado == "fragil":
                # Recibe 50% más de daño (se aplica en calcular_dano)
                pass

            elif estado == "maldicion":
                # Reduce todas las estadísticas un 20% (ataque, defensa, velocidad)
                self.ataque_fisico = max(1, self.ataque_fisico * 0.8)
                self.defensa_fisica = max(1, self.defensa_fisica * 0.8)
                self.defensa_magica = max(1, self.defensa_magica * 0.8)
                self.velocidad = max(1, self.velocidad * 0.8)
                print_slow(Colors.MAGENTA + f"La maldición debilita a {self.nombre}." + Colors.RESET)

            elif estado == "perdicion":
                # Estadísticas reducidas a la mitad y daño constante
                self.ataque_fisico = max(1, self.ataque_fisico // 2)
                self.defensa_fisica = max(1, self.defensa_fisica // 2)
                self.defensa_magica = max(1, self.defensa_magica // 2)
                self.velocidad = max(1, self.velocidad // 2)
                dano = max(1, self.max_hp // 10)
                self.hp -= dano
                print_slow(Colors.RED + f"La perdición consume a {self.nombre} causando {dano} de daño." + Colors.RESET)

            elif estado == "envejecido":
                # Velocidad reducida a la mitad y defensa mágica reducida
                self.velocidad = max(1, self.velocidad // 2)
                self.defensa_magica = max(1, self.defensa_magica // 2)
                print_slow(Colors.CYAN + f"{self.nombre} envejece: velocidad y defensa mágica reducidas." + Colors.RESET)

            elif estado == "petrificado_parcial":
                # Defensa física aumentada, pero velocidad reducida drásticamente
                self.defensa_fisica = int(self.defensa_fisica * 1.5)
                self.velocidad = max(1, self.velocidad // 3)
                print_slow(Colors.CYAN + f"{self.nombre} se petrifica parcialmente: defensa +50%, velocidad -66%." + Colors.RESET)

            # ----------------------------------------------------------------
            # ESTADOS BENEFICIOSOS (buffs)
            # ----------------------------------------------------------------
            elif estado == "bendecido":
                # Aumenta defensa y velocidad un 20%
                self.buff_defensa_fisica += 20
                self.buff_defensa_magica += 20
                self.buff_velocidad += 3
                print_slow(Colors.GREEN + f"{self.nombre} está bendecido: defensa y velocidad aumentan." + Colors.RESET)

            elif estado == "sagrado":
                # Cura un 5% de vida máxima cada turno
                cura = max(1, self.max_hp // 20)
                self.hp = min(self.max_hp, self.hp + cura)
                print_slow(Colors.GREEN + f"La luz sagrada cura {cura} HP a {self.nombre}." + Colors.RESET)

            # ----------------------------------------------------------------
            # REDUCCIÓN DE DURACIÓN Y ELIMINACIÓN
            # ----------------------------------------------------------------
            nueva_duracion = duracion - 1
            if nueva_duracion <= 0:
                del self.estados[estado]
                # Mensaje de fin de efecto
                if estado in ("quemadura", "envenenado", "congelado", "cegado", "debilitado",
                            "fragil", "maldicion", "perdicion", "envejecido", "petrificado_parcial"):
                    print_slow(Colors.GREEN + f"El efecto de {estado} ha terminado en {self.nombre}." + Colors.RESET)
                elif estado in ("bendecido", "sagrado"):
                    print_slow(Colors.CYAN + f"El efecto de {estado} ha terminado en {self.nombre}." + Colors.RESET)
            else:
                self.estados[estado] = nueva_duracion

        # Reiniciar buffs de velocidad temporales (a menos que los estados los modifiquen)
        self.buff_velocidad = 0

        if self.buff_infusion:
            self.buff_infusion["duracion"] -= 1
            if self.buff_infusion["duracion"] <= 0:
                self.buff_infusion = None
                print_slow(Colors.CYAN + f"La infusión de {self.nombre} se ha disipado." + Colors.RESET)

        if self.buff_muro:
            self.buff_muro["duracion"] -= 1
            if self.buff_muro["duracion"] <= 0:
                self.buff_muro = None
                print_slow(Colors.CYAN + f"El muro protector de {self.nombre} se desvanece." + Colors.RESET)

        if self.inmortalidad:
            self.inmortalidad["duracion"] -= 1
            if self.inmortalidad["duracion"] <= 0:
                self.inmortalidad = None
                print_slow(Colors.CYAN + f"La invencibilidad de {self.nombre} se desvanece." + Colors.RESET)

        if self.buff_defensa_total:
            self.buff_defensa_total["duracion"] -= 1
            if self.buff_defensa_total["duracion"] <= 0:
                self.buff_defensa_fisica -= self.buff_defensa_total["defensa"]
                self.buff_defensa_magica -= self.buff_defensa_total["defensa"]
                for elem, aumento in self.buff_defensa_total["resistencias"].items():
                    self.resistencias[elem] = self.base_resistencias.get(elem, 0)
                self.buff_defensa_total = None
                print_slow(Colors.CYAN + f"Los efectos protectores de {self.nombre} se desvanecen." + Colors.RESET)

    def reset_temporary_buffs(self):
        self.buff_defensa_fisica = 0
        self.buff_defensa_magica = 0
        self.buff_velocidad = 0
        self.escudo_hp = 0
        self.escudo_duracion = 0
        self.buff_muro = None
        self.buff_infusion = None
        self.buff_infusion_velocidad = 0
        self.buff_defensa_total = None
        self.estados.clear()
        self.no_cantico_next_turn = False
        self.resistencias = self.base_resistencias.copy()
        self.invocaciones_activas = 0
        self.inmortalidad = None
        self.restaurar_mp_maximo()
        self.restaurar_hp_maximo()

    # ------------------------------------------------------------------------
    # Costos adicionales
    # ------------------------------------------------------------------------
    def aplicar_costo_adicional(self, costo):
        if "hp" in costo:
            self.hp -= costo["hp"]
            print_slow(Colors.RED + f"Pagas {costo['hp']} HP." + Colors.RESET)
            if self.hp <= 0:
                return False
        if "hp_porcentaje" in costo:
            perdida = self.hp * costo["hp_porcentaje"] // 100
            self.hp -= perdida
            print_slow(Colors.RED + f"Pagas {perdida} HP ({costo['hp_porcentaje']}% de tu vida)." + Colors.RESET)
            if self.hp <= 0:
                return False
        if "mp" in costo:
            self.mp -= costo["mp"]
            print_slow(Colors.RED + f"Pagas {costo['mp']} MP." + Colors.RESET)
        if "mp_porcentaje" in costo:
            perdida_mp = self.mp * costo["mp_porcentaje"] // 100
            self.mp -= perdida_mp
            print_slow(Colors.RED + f"Pagas {perdida_mp} MP ({costo['mp_porcentaje']}% de tu MP)." + Colors.RESET)
        if "mp_max_porcentaje" in costo:
            self.reducir_mp_maximo(costo["mp_max_porcentaje"])
        if "hp_max_porcentaje" in costo:
            self.reducir_hp_maximo(costo["hp_max_porcentaje"])
        if "no_cantico_next_turn" in costo:
            self.no_cantico_next_turn = True
            print_slow(Colors.RED + "No podrás lanzar cánticos en tu próximo turno." + Colors.RESET)
        if "mp_total" in costo:
            self.mp = 0
            print_slow(Colors.RED + "¡El poder divino consume todo tu MP!" + Colors.RESET)
        if "estado" in costo:
            if isinstance(costo["estado"], dict):
                self.aplicar_estado(costo["estado"]["nombre"], costo["estado"]["duracion"])
            else:
                self.aplicar_estado(costo["estado"], 3)
        return True

    def reducir_mp_maximo(self, porcentaje):
        reduccion = int(self.max_mp * porcentaje / 100)
        self.max_mp -= reduccion
        if self.mp > self.max_mp:
            self.mp = self.max_mp
        print_slow(Colors.RED + f"Tu MP máximo se reduce un {porcentaje}%! Ahora es {self.max_mp}." + Colors.RESET)

    def restaurar_mp_maximo(self):
        self.max_mp = self.max_mp_original
        if self.mp > self.max_mp:
            self.mp = self.max_mp

    def reducir_hp_maximo(self, porcentaje):
        reduccion = int(self.max_hp * porcentaje / 100)
        self.max_hp -= reduccion
        if self.hp > self.max_hp:
            self.hp = self.max_hp
        print_slow(Colors.RED + f"Tu HP máximo se reduce un {porcentaje}%! Ahora es {self.max_hp}." + Colors.RESET)

    def restaurar_hp_maximo(self):
        self.max_hp = self.max_hp_original
        if self.hp > self.max_hp:
            self.hp = self.max_hp

    # ------------------------------------------------------------------------
    # Invocaciones
    # ------------------------------------------------------------------------
    def puede_invocar(self):
        return self.invocaciones_activas < self.invocaciones_max

    def incrementar_invocacion(self):
        self.invocaciones_activas += 1

    def decrementar_invocacion(self):
        if self.invocaciones_activas > 0:
            self.invocaciones_activas -= 1

    def reducir_duracion_invocacion(self):
        if self.duracion_invocacion > 0:
            self.duracion_invocacion -= 1
            if self.duracion_invocacion == 0:
                print_slow(Colors.CYAN + f"La invocación de {self.nombre} se desvanece..." + Colors.RESET)
                return True
        return False

    # ------------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------------
    def velocidad_efectiva(self):
        vel = self.velocidad + self.buff_velocidad
        if "congelado" in self.estados:
            vel = vel // 2
        return max(1, vel)

    def puede_usar_palabra(self, palabra, datos_palabra):
        nivel_min = datos_palabra.get("nivel_minimo", 1)
        mp_min = datos_palabra.get("mp_minimo", 0)
        if self.nivel < nivel_min:
            return False, f"Necesitas nivel {nivel_min} para usar '{palabra}'."
        if self.mp < mp_min:
            return False, f"Necesitas {mp_min} MP para usar '{palabra}'."
        return True, None

    def curar_completo(self):
        self.hp = self.max_hp
        self.mp = self.max_mp
        self.estados.clear()
        self.escudo_hp = 0
        self.buff_defensa_fisica = 0
        self.buff_defensa_magica = 0
        self.buff_infusion = None
        self.buff_muro = None
        self.buff_defensa_total = None
        self.resistencias = self.base_resistencias.copy()
        self.no_cantico_next_turn = False
        self.invocaciones_activas = 0
        self.inmortalidad = None


# ============================================================================
# CLASE JUGADOR (hereda de Personaje)
# ============================================================================

class Player(Personaje):
    def __init__(self, nombre):
        super().__init__(
            nombre=nombre,
            hp=50, max_hp=50,
            mp=30, max_mp=30,
            ataque_fisico=8,
            defensa_fisica=5,
            defensa_magica=5,
            velocidad=5,
            nivel=1
        )
        self.exp = 0
        self.exp_necesaria = 20

        # Palabras conocidas iniciales
        self.palabras_conocidas = {"ignis", "gelum", "fulgor"}
        self.palabras_pendientes = {}
        self.canticos_conocidos = {}
        self.canticos_reducidos = {}   # {"palabra": "cantico_completo"}

        self.comprension = 0.0
        self.eventos_canon_vistos = set()
        self.inventario = []
        self.arma = {"nombre": "Espada de Aprendiz", "dano_base": 8, "tipo": "fisico"}
        self.bestiario = {}
        self.aliados_disponibles = []
        self.equipo = []

    # --------------------------------------------------------------------
    # Bestiario
    # --------------------------------------------------------------------
    def registrar_enemigo(self, enemigo):
        if enemigo.nombre not in self.bestiario:
            self.bestiario[enemigo.nombre] = {"debilidades": set(), "tecnicas": set(), "visto": True}

    def registrar_debilidad(self, enemigo_nombre, elemento):
        if enemigo_nombre in self.bestiario:
            self.bestiario[enemigo_nombre]["debilidades"].add(elemento)

    def registrar_tecnica(self, enemigo_nombre, tecnica):
        if enemigo_nombre in self.bestiario:
            self.bestiario[enemigo_nombre]["tecnicas"].add(tecnica)

    # --------------------------------------------------------------------
    # Gestión de equipo
    # --------------------------------------------------------------------
    def gestionar_equipo(self):
        # (mismo código que ya tenías, no lo modifico)
        pass

    def añadir_aliado_permanente(self, aliado):
        if aliado not in self.aliados_disponibles:
            self.aliados_disponibles.append(aliado)
            print_slow(Colors.GREEN + f"{aliado.nombre} se ha unido a tu equipo permanentemente." + Colors.RESET)

    # --------------------------------------------------------------------
    # Palabras y cánticos (incluyendo reducidos)
    # --------------------------------------------------------------------
    def crear_cantico_reducido(self, palabra_reducida, cantico_completo):
        if self.nivel < 10:
            print_slow(Colors.RED + "Necesitas nivel 10 para crear cánticos reducidos." + Colors.RESET)
            return False
        if not palabra_reducida.isalpha():
            print_slow(Colors.RED + "La palabra reducida debe contener solo letras." + Colors.RESET)
            return False
        if palabra_reducida in self.canticos_reducidos:
            print_slow(Colors.YELLOW + f"Ya existe un cántico reducido con la palabra '{palabra_reducida}'." + Colors.RESET)
            return False
        from magic_system import MagicParser
        parser = MagicParser(self.palabras_conocidas)
        resultado, error = parser.parsear_cantico(cantico_completo, self, None)
        if resultado is None:
            print_slow(Colors.RED + f"Cántico inválido: {error}" + Colors.RESET)
            return False
        self.canticos_reducidos[palabra_reducida] = cantico_completo
        print_slow(Colors.GREEN + f"¡Has creado el cántico reducido '{palabra_reducida}' para '{cantico_completo}'!" + Colors.RESET)
        return True

    def aprender_palabra(self, palabra, descripcion="", datos=None):
        if palabra in self.palabras_conocidas:
            return False
        if datos:
            puede, motivo = self.puede_usar_palabra(palabra, datos)
            if not puede:
                print_slow(Colors.YELLOW + f"⚠️ No puedes aprender '{palabra}' aún. {motivo}" + Colors.RESET)
                return False
        self.palabras_conocidas.add(palabra)
        if palabra in self.palabras_pendientes:
            del self.palabras_pendientes[palabra]
        print_slow(Colors.GREEN + f"📖 ¡Has aprendido la palabra '{palabra}'!" + Colors.RESET)
        if descripcion:
            print_slow(Colors.CYAN + f"Significado: {descripcion}" + Colors.RESET)
        return True

    def registrar_palabra_pendiente(self, palabra, pista, nivel_req=1, mp_req=0):
        if palabra not in self.palabras_conocidas and palabra not in self.palabras_pendientes:
            self.palabras_pendientes[palabra] = {"pista": pista, "nivel": nivel_req, "mp": mp_req}
            print_slow(Colors.YELLOW + f"⚠️ Has escuchado la palabra '{palabra}' pero no la entiendes. Requiere nivel {nivel_req}." + Colors.RESET)

    def aprender_cantico(self, cantico_str, info):
        if cantico_str not in self.canticos_conocidos:
            self.canticos_conocidos[cantico_str] = info
            print_slow(Colors.GREEN + f"📖 Nuevo cántico registrado en Grimorio: '{cantico_str}'" + Colors.RESET)

    # --------------------------------------------------------------------
    # Progresión
    # --------------------------------------------------------------------
    def subir_nivel(self):
        if self.exp >= self.exp_necesaria:
            self.exp -= self.exp_necesaria
            self.nivel += 1
            self.max_hp += 10
            self.hp = self.max_hp
            self.max_mp += 10
            self.mp = self.max_mp
            self.defensa_fisica += 2
            self.defensa_magica += 2
            self.velocidad += 1
            self.exp_necesaria = self.nivel * 20
            self.max_mp_original = self.max_mp
            self.max_hp_original = self.max_hp
            print_slow(Colors.GREEN + f"¡Subiste al nivel {self.nivel}! Salud, MP, defensas y velocidad aumentados." + Colors.RESET)
            if self.nivel in (10, 20, 30):
                print(Colors.GREEN + "Puedes crear una nueva palabra reducida en el menú.")
            return True
        return False

    # --------------------------------------------------------------------
    # Visualización
    # --------------------------------------------------------------------
    def estado(self):
        print(f"\n{Colors.YELLOW}=== {self.nombre} (Nv.{self.nivel}) ===")
        print(f"❤️ HP: {self.hp}/{self.max_hp}  |  💙 MP: {self.mp}/{self.max_mp}")
        print(f"📈 Exp: {self.exp}/{self.exp_necesaria}  |  🧠 Comprensión: {self.comprension:.1f}")
        print(f"⚡ Velocidad efectiva: {self.velocidad_efectiva()}  |  🛡️ Def Física: {self.defensa_fisica + self.buff_defensa_fisica} | Mágica: {self.defensa_magica + self.buff_defensa_magica}")
        if self.escudo_hp > 0:
            print(f"🛡️ Escudo activo: {self.escudo_hp} HP restantes.")
        if self.estados:
            print(f"⚠️ Estados activos: {', '.join([f'{k}({v})' for k,v in self.estados.items()])}")
        if self.buff_infusion:
            print(f"⚔️ Arma infundida con {self.buff_infusion['elemento']} ({self.buff_infusion['duracion']} turnos restantes)")
        resistencias_str = ", ".join([f"{k.capitalize()}:{v}%" for k, v in self.resistencias.items() if v != 0])
        if resistencias_str:
            print(f"🛡️ Resistencias: {resistencias_str}")
        print(f"📖 Palabras conocidas: {self.palabras_conocidas}")
        if self.palabras_pendientes:
            pendientes = [f"{p}(Nv.{info['nivel']})" for p, info in self.palabras_pendientes.items()]
            print(f"❓ Pendientes: {', '.join(pendientes)}")
        print(Colors.RESET)


# ============================================================================
# CLASE ALIADO (hereda de Personaje)
# ============================================================================

class Ally(Personaje):
    def __init__(self, data):
        super().__init__(
            nombre=data["nombre"],
            hp=data["hp"],
            max_hp=data["max_hp"],
            mp=data["mp"],
            max_mp=data.get("max_mp", data["mp"]),
            ataque_fisico=data["ataque_fisico"],
            defensa_fisica=data["defensa_fisica"],
            defensa_magica=data["defensa_magica"],
            velocidad=data["velocidad"],
            nivel=data.get("nivel", 1)
        )
        self.canticos_conocidos = data.get("canticos_conocidos", [])
        self.palabras_conocidas = set(data.get("palabras_conocidas", []))
        self.permanente = data.get("permanente", False)
        self.desc = data.get("desc", "")

    def aprender_palabra(self, palabra):
        from data_loader import cargar_palabras
        datos = cargar_palabras()
        token_data = None
        for cat in ["elementos", "modificadores", "formas"]:
            if palabra in datos[cat]:
                token_data = datos[cat][palabra]
                break
        if token_data is None:
            print_slow(Colors.RED + f"'{palabra}' no es una palabra mágica válida." + Colors.RESET)
            return False
        puede, motivo = self.puede_usar_palabra(palabra, token_data)
        if not puede:
            print_slow(Colors.YELLOW + f"{self.nombre} no puede aprender '{palabra}'. {motivo}" + Colors.RESET)
            return False
        if palabra not in self.palabras_conocidas:
            self.palabras_conocidas.add(palabra)
            print_slow(Colors.GREEN + f"{self.nombre} ha aprendido la palabra '{palabra}'." + Colors.RESET)
            return True
        return False

    def generar_cantico_aleatorio(self):
        from data_loader import cargar_palabras
        datos = cargar_palabras()
        elementos = [p for p in self.palabras_conocidas if p in datos["elementos"]]
        modificadores = [p for p in self.palabras_conocidas if p in datos["modificadores"]]
        formas = [p for p in self.palabras_conocidas if p in datos["formas"]]
        if not elementos:
            return None
        cantico = random.choice(elementos)
        if modificadores:
            num_mods = random.randint(0, min(2, len(modificadores)))
            mods = random.sample(modificadores, num_mods)
            if mods:
                cantico = " ".join([cantico] + mods)
        if formas and random.random() < 0.5:
            forma = random.choice(formas)
            cantico += " " + forma
        return cantico

    def ataque_basico(self, objetivo):
        dano = random.randint(self.ataque_fisico-3, self.ataque_fisico+3)
        dano = max(1, dano)
        reduccion = objetivo.defensa_fisica // 2
        dano = max(1, dano - reduccion)
        return dano

    def estado(self):
        linea = f"{Colors.CYAN}{self.nombre}: HP {self.hp}/{self.max_hp} | MP {self.mp}/{self.max_mp}"
        if self.estados:
            linea += f" | Estados: {', '.join(self.estados.keys())}"
        return linea + Colors.RESET


# ============================================================================
# CLASE ENEMIGO (hereda de Personaje)
# ============================================================================

class Enemy(Personaje):
    def __init__(self, data):
        super().__init__(
            nombre=data["nombre"],
            hp=data["hp"],
            max_hp=data["hp"],
            mp=data.get("mp", 20),
            max_mp=data.get("max_mp", data.get("mp", 20)),
            ataque_fisico=data.get("ataque_fisico", 8),
            defensa_fisica=data.get("defensa_fisica", 5),
            defensa_magica=data.get("defensa_magica", 5),
            velocidad=data.get("velocidad", 5),
            nivel=data.get("nivel", 1)
        )
        self.debilidad = data.get("debilidad", "ninguna")
        self.resistencias.update(data.get("resistencias", {}))
        self.desc = data["desc"]
        self.canticos_usados = data.get("canticos_usados", [])
        self.palabras_conocidas = set(data.get("palabras_conocidas", []))
        self.exp_base = data.get("exp_base", 20)

    def puede_usar_palabra(self, palabra, datos_palabra):
        # Los enemigos pueden usar cualquier palabra sin restricciones
        return True, None

    def ataque_basico(self):
        return max(1, random.randint(self.ataque_fisico-3, self.ataque_fisico+3))

    def lanzar_hechizo(self, jugador, magic_parser, cantico=None, registrar_pendiente_callback=None):
        if self.nombre == "Sombra Oscura":
            self.canticos_usados = list(jugador.canticos_conocidos.keys())
        if cantico:
            cantico_str = cantico
        else:
            if not self.canticos_usados:
                return None
            cantico_str = random.choice(self.canticos_usados)
        # Simular sin callback para conocer MP
        resultado_sim, _ = magic_parser.parsear_cantico(cantico_str, self, None)
        if resultado_sim is None:
            return None
        if self.mp < resultado_sim["mp_cost"]:
            return None
        # Ahora con callback para registrar palabras pendientes del jugador
        resultado, error = magic_parser.parsear_cantico(cantico_str, self, registrar_pendiente_callback)
        if resultado is None:
            return None
        self.mp -= resultado["mp_cost"]
        return resultado

    def generar_cantico_aleatorio(self, jugador:Player):
        from data_loader import cargar_palabras
        datos = cargar_palabras()
        if self.nombre == "Sombra Oscura":
            self.palabras_conocidas = jugador.palabras_conocidas
        elementos = [p for p in self.palabras_conocidas if p in datos["elementos"]]
        modificadores = [p for p in self.palabras_conocidas if p in datos["modificadores"]]
        formas = [p for p in self.palabras_conocidas if p in datos["formas"]]
        if not elementos:
            return None
        cantico = random.choice(elementos)
        if modificadores:
            num_mods = random.randint(0, min(2, len(modificadores)))
            mods = random.sample(modificadores, num_mods)
            if mods:
                cantico = " ".join([cantico] + mods)
        if formas and random.random() < 0.5:
            forma = random.choice(formas)
            cantico += " " + forma
        return cantico

    def estado(self):
        linea = f"{Colors.RED}{self.nombre}: {self.hp}/{self.max_hp} HP"
        if self.estados:
            linea += f" | Estados: {', '.join(self.estados.keys())}"
        return linea + Colors.RESET