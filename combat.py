# ============================================================================
# combat.py - Sistema de combate por turnos con aliados, enemigos e invocaciones
# ============================================================================
# Este módulo contiene la función principal combate_con_aliados que gestiona
# un combate entre el jugador, sus aliados (permanentes o temporales) y enemigos.
# Soporta selección de objetivos, hechizos de apoyo y daño, área, poli (múltiples
# objetivos), invocaciones, límite de aliados (5), límite de invocaciones (2),
# efectos de tiempo, caóticos, sagrados, santuario, etc.
# ============================================================================

import random
from utils import print_slow, Colors, pausa, mostrar_grimorio, limpiar_pantalla
from magic_system import MagicParser
from models import Ally, Enemy, Player
from data_loader import cargar_invocaciones


# ----------------------------------------------------------------------------
# FUNCIONES AUXILIARES DE CÁLCULO Y EFECTOS
# ----------------------------------------------------------------------------

def calcular_dano(dano_base, tipo_elemento, defensor, es_magico=True, penetracion=0, mp_actual=None, mp_max=None, atacante=None):
    """
    Calcula el daño final después de aplicar defensa, resistencias y escalado por MP.
    """
    if es_magico:
        reduccion = defensor.defensa_magica
    else:
        reduccion = defensor.defensa_fisica
    reduccion = int(reduccion * (100 - penetracion) / 100)
    resistencia = defensor.resistencias.get(tipo_elemento, 0)
    factor = 1 - (resistencia / 100)
    dano = max(1, dano_base - reduccion // 2)
    dano = int(dano * factor)
    if mp_actual is not None and mp_max is not None and mp_max > 0:
        factor_mp = 1 + (mp_actual / mp_max) * 0.5
        dano = int(dano * factor_mp)
    # Aplicar debilitado del atacante (reduce daño causado)
    if atacante and "debilitado" in atacante.estados:
        dano = int(dano * 0.7)
        print_slow(Colors.MAGENTA + "El atacante está debilitado: daño reducido un 30%." + Colors.RESET)
    # Aplicar frágil del defensor (aumenta daño recibido)
    if "fragil" in defensor.estados:
        dano = int(dano * 1.5)
        print_slow(Colors.MAGENTA + "El defensor está frágil: daño aumentado un 50%." + Colors.RESET)
    return max(1, dano)


def aplicar_efectos(efectos, objetivo:Player | Enemy | Ally, es_jugador:bool, jugador:Player=None, aliados_vivos:list[Ally] | Ally | None = None, enemigos_vivos:list[Enemy] | Enemy | None = None):
    """
    Aplica una lista de efectos a un objetivo (estados, escudos, buffs, curaciones, etc.).

    Args:
        efectos (Any): Efectos a aplicar
        objetivo (Player o Enemy o Ally): Objetivo al q se le aplica el efecto.
        es_jugador (bool): Define si el lanzador es Player o no.
        jugador (Player): Instancia del Player.
        aliados_vivos (list[Ally] o Ally o None): Lista de instancias o instancia de Aliados.
        enemigos_vivos (list[Enemy] o Enemy o None): Lista de instancias o instancia de Enemigos.

    """
    for ef in efectos:
        # Efecto: estado alterado (quemadura, congelado, maldición, etc.)
        if ef["tipo"] == "estado":
            objetivo.aplicar_estado(ef["nombre"], ef["duracion"])

        # Efecto: escudo absorbente
        elif ef["tipo"] == "escudo":
            if hasattr(objetivo, 'escudo_hp'):
                valor = ef["valor"] + (jugador.nivel * 2 if es_jugador and jugador else 0)
                objetivo.escudo_hp = valor
                objetivo.escudo_duracion = 3
                print_slow(Colors.CYAN + f"🛡️ Escudo mágico creado para {objetivo.nombre}. Absorberá {valor} de daño." + Colors.RESET)

        # Efecto: buff de defensa (porcentual)
        elif ef["tipo"] == "buff_defensa":
            objetivo.buff_defensa_fisica += ef["valor"]
            objetivo.buff_defensa_magica += ef["valor"]
            print_slow(Colors.GREEN + f"La defensa de {objetivo.nombre} aumenta un {ef['valor']}%." + Colors.RESET)

        # Efecto: buff de defensa total (clipeus) - aumenta defensa y resistencias elementales
        elif ef["tipo"] == "buff_defensa_total":
            if hasattr(objetivo, 'buff_defensa_total'):
                valor = ef["valor"]
                elemento = ef["elemento"]
                duracion = ef.get("duracion", 3)
                if objetivo.buff_defensa_total is None:
                    objetivo.buff_defensa_total = {"defensa": 0, "resistencias": {}, "duracion": 0}
                objetivo.buff_defensa_total["defensa"] += valor
                objetivo.buff_defensa_total["resistencias"][elemento] = objetivo.buff_defensa_total["resistencias"].get(elemento, 0) + 20
                objetivo.buff_defensa_total["duracion"] = max(objetivo.buff_defensa_total["duracion"], duracion)
                objetivo.buff_defensa_fisica += valor
                objetivo.buff_defensa_magica += valor
                if hasattr(objetivo, 'resistencias'):
                    objetivo.resistencias[elemento] = objetivo.resistencias.get(elemento, 0) + 20
                    nombre_elem = elemento.capitalize()
                    print_slow(Colors.GREEN + f"La resistencia de {objetivo.nombre} a {nombre_elem} aumenta un 20%." + Colors.RESET)
                print_slow(Colors.CYAN + f"🛡️ Escudo defensivo en {objetivo.nombre}: defensa +{valor}." + Colors.RESET)

        # Efecto: buff de velocidad
        elif ef["tipo"] == "buff_velocidad":
            objetivo.buff_velocidad += ef["valor"]
            print_slow(Colors.GREEN + f"La velocidad de {objetivo.nombre} aumenta en {ef['valor']}." + Colors.RESET)

        # Efecto: muro protector (reduce daño entrante)
        elif ef["tipo"] == "muro":
            if hasattr(objetivo, 'buff_muro'):
                objetivo.buff_muro = {"reduccion": ef["reduccion"], "duracion": ef["duracion"]}
                print_slow(Colors.CYAN + f"🏰 Muro protector en {objetivo.nombre}. Reduce daño entrante un {ef['reduccion']}% por {ef['duracion']} turnos." + Colors.RESET)

        # Efecto: curación porcentual (ej. 30% de vida máxima)
        elif ef["tipo"] == "cura_porcentaje":
            if ef["objetivo"] == "aliados" and aliados_vivos is not None:
                objetivos = [jugador] + aliados_vivos if es_jugador else aliados_vivos
                for obj in objetivos:
                    cura = int(obj.max_hp * ef["valor"] / 100)
                    obj.hp = min(obj.max_hp, obj.hp + cura)
                    print_slow(Colors.GREEN + f"{obj.nombre} recupera {cura} HP ({ef['valor']}%)." + Colors.RESET)
            elif ef["objetivo"] == "enemigos" and enemigos_vivos is not None:
                objetivos = enemigos_vivos
                for obj in objetivos:
                    cura = int(obj.max_hp * ef["valor"] / 100)
                    obj.hp = min(obj.max_hp, obj.hp + cura)
                    print_slow(Colors.GREEN + f"{obj.nombre} recupera {cura} HP ({ef['valor']}%)." + Colors.RESET)

        # Efecto: curación total (100% de vida)
        elif ef["tipo"] == "cura_total":
            if ef["objetivo"] == "aliados" and aliados_vivos is not None:
                objetivos = [jugador] + aliados_vivos if es_jugador else aliados_vivos
                for obj in objetivos:
                    obj.hp = obj.max_hp
                    print_slow(Colors.GREEN + f"{obj.nombre} recupera toda su vida." + Colors.RESET)
            elif ef["objetivo"] == "enemigos" and enemigos_vivos is not None:
                objetivos = enemigos_vivos
                for obj in objetivos:
                    obj.hp = obj.max_hp
                    print_slow(Colors.GREEN + f"{obj.nombre} recupera toda su vida." + Colors.RESET)

        # Efecto: recuperación total de MP
        elif ef["tipo"] == "recuperar_mp_total":
            if ef["objetivo"] == "aliados" and aliados_vivos is not None:
                objetivos = [jugador] + aliados_vivos if es_jugador else aliados_vivos
                for obj in objetivos:
                    obj.mp = obj.max_mp
                    print_slow(Colors.CYAN + f"{obj.nombre} recupera todo su MP." + Colors.RESET)
            elif ef["objetivo"] == "enemigos" and enemigos_vivos is not None:
                objetivos = enemigos_vivos
                for obj in objetivos:
                    obj.mp = obj.max_mp
                    print_slow(Colors.CYAN + f"{obj.nombre} recupera todo su MP." + Colors.RESET)

        # Efecto: aumento de resistencias elementales en área
        elif ef["tipo"] == "resistencia_todos":
            if isinstance(objetivo, Player) or isinstance(objetivo, Ally):
                if aliados_vivos is not None:
                    objetivos = [jugador] + aliados_vivos if es_jugador else aliados_vivos
                    for obj in objetivos:
                        for elem in obj.resistencias.keys():
                            obj.resistencias[elem] += ef["valor"]
                        print_slow(Colors.GREEN + f"Las resistencias elementales de {obj.nombre} aumentan un {ef['valor']}%." + Colors.RESET)
            else:
                if enemigos_vivos is not None:
                    objetivos = enemigos_vivos
                    for obj in objetivos:
                        for elem in obj.resistencias.keys():
                            obj.resistencias[elem] += ef["valor"]
                        print_slow(Colors.GREEN + f"Las resistencias elementales de {obj.nombre} aumentan un {ef['valor']}%." + Colors.RESET)

        # Efecto: muro para todo el equipo
        elif ef["tipo"] == "muro_equipo":
            if isinstance(objetivo, Player) or isinstance(objetivo, Ally):
                if aliados_vivos is not None:
                    objetivos = [jugador] + aliados_vivos if es_jugador else aliados_vivos
                    for obj in objetivos:
                        obj.buff_muro = {"reduccion": ef["reduccion"], "duracion": ef["duracion"]}
                        print_slow(Colors.CYAN + f"Muro protector en {obj.nombre}: reduce daño entrante un {ef['reduccion']}%." + Colors.RESET)
            else:
                if enemigos_vivos is not None:
                    objetivos = enemigos_vivos
                    for obj in objetivos:
                        obj.buff_muro = {"reduccion": ef["reduccion"], "duracion": ef["duracion"]}
                        print_slow(Colors.CYAN + f"Muro protector en {obj.nombre}: reduce daño entrante un {ef['reduccion']}%." + Colors.RESET)

        # Efecto: buff de defensa para todo el equipo
        elif ef["tipo"] == "buff_defensa_equipo":
            if isinstance(objetivo, Player) or isinstance(objetivo, Ally):
                if aliados_vivos is not None:
                    objetivos = [jugador] + aliados_vivos if es_jugador else aliados_vivos
                    for obj in objetivos:
                        obj.buff_defensa_fisica += ef["valor"]
                        obj.buff_defensa_magica += ef["valor"]
                        print_slow(Colors.GREEN + f"La defensa de {obj.nombre} aumenta un {ef['valor']}%." + Colors.RESET)
            else:
                if enemigos_vivos is not None:
                    objetivos = enemigos_vivos
                    for obj in objetivos:
                        obj.buff_defensa_fisica += ef["valor"]
                        obj.buff_defensa_magica += ef["valor"]
                        print_slow(Colors.GREEN + f"La defensa de {obj.nombre} aumenta un {ef['valor']}%." + Colors.RESET)

        # Efecto: daño a todos los enemigos (efecto de área)
        elif ef["tipo"] == "dano_todos":
            if es_jugador is True and isinstance(objetivo, Enemy) or es_jugador is False and isinstance(objetivo, Enemy) or es_jugador:
                if enemigos_vivos is not None:
                    for e in enemigos_vivos:
                        if not e.inmortalidad:
                            # Verificar si el atacante está cegado
                            if hasattr(e, 'estados') and "cegado" in e.estados:
                                if random.random() < 0.3:  # 30% de fallo
                                    print_slow(Colors.MAGENTA + f"{e.nombre} está cegado y falla el ataque." + Colors.RESET)
                                    return  # saltar el ataque
                            dano = calcular_dano(ef["dano_base"], ef["tipo_elemento"], e, True, 0, e.mp, e.max_mp, e)
                            e.hp -= dano
                            print_slow(f"El hechizo causa {dano} de daño de {ef['tipo_elemento']} a {e.nombre}.")
                        else:
                            print_slow(f"El hechizo no le causa daño a {e.nombre} es inmortal!.")
            else:
                if not jugador.inmortalidad:
                    # Verificar si el atacante está cegado
                    if hasattr(jugador, 'estados') and "cegado" in jugador.estados:
                        if random.random() < 0.3:  # 30% de fallo
                            print_slow(Colors.MAGENTA + f"{jugador.nombre} está cegado y falla el ataque." + Colors.RESET)
                            return  # saltar el ataque
                    dano = calcular_dano(ef["dano_base"], ef["tipo_elemento"], jugador, True, 0, jugador.mp, jugador.max_mp, jugador)
                    jugador.hp -= dano
                    print_slow(f"El hechizo causa {dano} de daño de {ef['tipo_elemento']} a {jugador.nombre}.")
                else:
                    print_slow(f"El hechizo no le causa daño a {jugador.nombre} es inmortal!.")
                if aliados_vivos is not None:
                    for a in aliados_vivos:
                        if not a.inmortalidad:
                            if hasattr(a, 'estados') and "cegado" in a.estados:
                                if random.random() < 0.3:  # 30% de fallo
                                    print_slow(Colors.MAGENTA + f"{a.nombre} está cegado y falla el ataque." + Colors.RESET)
                                    return  # saltar el ataque
                            dano = calcular_dano(ef["dano_base"], ef["tipo_elemento"], a, True, 0, a.mp, a.max_mp, a)
                            a.hp -= dano
                            print_slow(f"El hechizo causa {dano} de daño de {ef['tipo_elemento']} a {a.nombre}.")
                        else:
                            print_slow(f"El hechizo no le causa daño a {a.nombre} es inmortal!.")

        # Efecto: curación a todos los aliados (valor fijo)
        elif ef["tipo"] == "cura_aliados":
            if isinstance(objetivo, Player) or isinstance(objetivo, Ally):
                if aliados_vivos is not None:
                    objetivos = [jugador] + aliados_vivos if es_jugador else aliados_vivos
                    for obj in objetivos:
                        cura = ef["cura_base"]
                        obj.hp = min(obj.max_hp, obj.hp + cura)
                        print_slow(Colors.GREEN + f"{obj.nombre} recibe {cura} de curación." + Colors.RESET)
            else:
                if enemigos_vivos is not None:
                    objetivos = enemigos_vivos
                    for obj in objetivos:
                        cura = ef["cura_base"]
                        obj.hp = min(obj.max_hp, obj.hp + cura)
                        print_slow(Colors.GREEN + f"{obj.nombre} recibe {cura} de curación." + Colors.RESET)

        # Efecto: penalización de MP máximo (reducción permanente en combate)
        elif ef["tipo"] == "penalizacion_mp_max":
            reduccion = int(jugador.max_mp * ef["valor"] / 100)
            jugador.max_mp -= reduccion
            if jugador.mp > jugador.max_mp:
                jugador.mp = jugador.max_mp
            print_slow(Colors.RED + f"Tu MP máximo se reduce en {ef['valor']}% (ahora {jugador.max_mp})." + Colors.RESET)

        # ---------- NUEVOS EFECTOS (atributos booleanos) ----------
        # Efecto: extender duración (aeternus)
        elif ef["tipo"] == "extender_duracion":
            if hasattr(objetivo, 'buff_defensa_total') and objetivo.buff_defensa_total:
                objetivo.buff_defensa_total["duracion"] += ef["valor"]
            if hasattr(objetivo, 'buff_muro') and objetivo.buff_muro:
                objetivo.buff_muro["duracion"] += ef["valor"]
            if objetivo.buff_infusion:
                objetivo.buff_infusion["duracion"] += ef["valor"]
            print_slow(Colors.CYAN + f"La duración de los buffs de {objetivo.nombre} se extiende {ef['valor']} turnos." + Colors.RESET)

        # Efecto: tiempo (tempus)
        elif ef["tipo"] == "tiempo":
            # Si es apoyo (curación o buff) sobre aliado: turno extra (aumento masivo de velocidad)
            # Si es daño sobre enemigo: congelar
            if objetivo == jugador or (aliados_vivos and objetivo in aliados_vivos):
                objetivo.buff_velocidad += 50  # turno extra garantizado en la siguiente ronda
                print_slow(Colors.CYAN + f"¡El tiempo se distorsiona! {objetivo.nombre} actuará primero el próximo turno." + Colors.RESET)
            else:
                objetivo.aplicar_estado("congelado", 2)
                print_slow(Colors.CYAN + f"¡El tiempo se detiene! {objetivo.nombre} queda congelado." + Colors.RESET)

        # Efecto: sagrado (se aplica en cálculo de daño, no aquí)
        elif ef["tipo"] == "sagrado":
            # Marcador para que en calcular_dano se ignore resistencia oscura
            # Se puede implementar pasando un flag, pero por simplicidad se maneja en combat
            pass

        # Efecto: caótico (efecto aleatorio)
        elif ef["tipo"] == "caotico":
            rand = random.random()
            if rand < 0.33:
                #Se realiza el calculo dentro de combate_con_aliados en la linea 661
                pass
            elif rand < 0.66:
                if hasattr(objetivo, 'defensa_fisica'):
                    objetivo.defensa_fisica = max(0, objetivo.defensa_fisica // 2)
                    objetivo.defensa_magica = max(0, objetivo.defensa_magica // 2)
                    print_slow(Colors.MAGENTA + "¡El caos reduce la defensa del enemigo a la mitad!" + Colors.RESET)
            else:
                print_slow(Colors.MAGENTA + "El caos no produce efectos adicionales." + Colors.RESET)

        # Efecto: renovación (renovar buffs)
        elif ef["tipo"] == "renovacion":
            if hasattr(objetivo, 'buff_defensa_total') and objetivo.buff_defensa_total:
                objetivo.buff_defensa_total["duracion"] += ef["valor"]
            if hasattr(objetivo, 'buff_muro') and objetivo.buff_muro:
                objetivo.buff_muro["duracion"] += ef["valor"]
            if objetivo.buff_infusion:
                objetivo.buff_infusion["duracion"] += ef["valor"]
            print_slow(Colors.GREEN + f"Los efectos de {objetivo.nombre} se renuevan por {ef['valor']} turnos." + Colors.RESET)

        # Efecto: santuario (efecto persistente que cura al final de cada turno)
        elif ef["tipo"] == "santuario":
            if not hasattr(objetivo, 'santuario_activo'):
                objetivo.santuario_activo = {"duracion": ef["duracion"], "cura": ef["cura"]}
                print_slow(Colors.CYAN + f"¡Un santuario sagrado aparece! Curará {ef['cura']} HP cada turno." + Colors.RESET)

        # Efecto: inmortalidad (te vuelve invencible durate la duracion del efecto)
        elif ef["tipo"] == "inmortalidad":
            if hasattr(objetivo, 'inmortalidad'):
                objetivo.inmortalidad = ef
                print_slow(Colors.CYAN + f"¡{objetivo.nombre} se ha vuelto inmortal por {ef["duracion"]} turnos." + Colors.RESET)

        # Efecto: invocacion (controla las invocaciones en efectos)
        elif ef["tipo"] == "invocacion":
            inv_name = ef["invocacion"]
            inv_data = cargar_invocaciones().get(inv_name)
            if inv_data:
                if isinstance(objetivo, Player):
                    if objetivo.puede_invocar():
                        aliado_invocado = Ally(inv_data)
                        aliado_invocado.duracion_invocacion = inv_data.get("duracion_base", 3)
                        aliado_invocado.invocador = jugador
                        objetivo.incrementar_invocacion()
                        aliados_vivos.append(aliado_invocado)
                        print_slow(Colors.CYAN + f"¡{objetivo.nombre} invoca a {aliado_invocado.nombre}!" + Colors.RESET)
                    else:
                        print_slow(Colors.RED + f"No puedes invocar más. Ya tienes {objetivo.invocaciones_activas} invocaciones." + Colors.RESET)

                if isinstance(objetivo, Ally):
                    if objetivo.puede_invocar():
                        nuevo_aliado = Ally(inv_data)
                        nuevo_aliado.duracion_invocacion = inv_data.get("duracion_base", 3)
                        nuevo_aliado.invocador = objetivo
                        objetivo.incrementar_invocacion()
                        aliados_vivos.append(nuevo_aliado)
                        print_slow(Colors.CYAN + f"{objetivo.nombre} invoca a {nuevo_aliado.nombre}!" + Colors.RESET)
                    else:
                        print_slow(Colors.RED + f"No puedes invocar más. Ya tienes {objetivo.invocaciones_activas} invocaciones." + Colors.RESET)

                if isinstance(objetivo, Enemy):
                    if objetivo.puede_invocar():
                        nuevo_enemigo = Enemy(inv_data)
                        nuevo_enemigo.duracion_invocacion = inv_data.get("duracion_base", 3)
                        nuevo_enemigo.invocador = objetivo
                        objetivo.incrementar_invocacion()
                        enemigos_vivos.append(nuevo_enemigo)
                        print_slow(Colors.RED + f"{objetivo.nombre} invoca a {nuevo_enemigo.nombre}!" + Colors.RESET)
                    else:
                        print_slow(Colors.RED + f"No puedes invocar más. Ya tienes {objetivo.invocaciones_activas} invocaciones." + Colors.RESET)

def obtener_objetivos_segun_hechizo(hechizo, aliados_vivos, enemigos_vivos, jugador):
    """
    Determina la lista de objetivos válidos según el tipo de hechizo y su alcance.
    """
    es_apoyo = (hechizo["tipo"] == "curacion" or hechizo.get("es_buff", False))
    if es_apoyo:
        candidatos = [jugador] + aliados_vivos
        if hechizo["alcance"] == "todos" or "omnis" in hechizo["nombre_hechizo"] or "globo" in hechizo["nombre_hechizo"] or "corona" in hechizo["nombre_hechizo"]:
            return candidatos
        else:
            return candidatos  # individual, se elegirá uno después
    else:
        candidatos = enemigos_vivos
        if hechizo["alcance"] == "todos" or "omnis" in hechizo["nombre_hechizo"] or "globo" in hechizo["nombre_hechizo"] or "corona" in hechizo["nombre_hechizo"]:
            return candidatos
        else:
            return candidatos


# ----------------------------------------------------------------------------
# FUNCIÓN PRINCIPAL DE COMBATE
# ----------------------------------------------------------------------------

def combate_con_aliados(jugador:Player, aliados_temporales, enemigos):
    """
    Gestiona un combate por turnos entre el jugador, sus aliados y los enemigos.
    Retorna "derrota" si el jugador pierde, "huida" si escapa, True si victoria.
    """
    # ========================================================================
    # 1. PREPARACIÓN: COMBINAR ALIADOS Y VALIDAR EQUIPO (máx 5)
    # ========================================================================
    todos_aliados = jugador.equipo.copy() + aliados_temporales
    if len(todos_aliados) > 5:
        print_slow(Colors.RED + f"¡Demasiados aliados! Tienes {len(todos_aliados)} aliados, pero solo pueden participar 5." + Colors.RESET)
        print_slow("Selecciona 5 aliados para el combate:")
        seleccionados = []
        for i, a in enumerate(todos_aliados, 1):
            print(f"{i}. {a.nombre} (HP: {a.hp}/{a.max_hp}) - Nv.{a.nivel}")
        while len(seleccionados) < 5:
            try:
                try:
                    idx = int(input("Elige el número del aliado: ")) - 1
                except:
                    idx = 0
                if 0 <= idx < len(todos_aliados) and todos_aliados[idx] not in seleccionados:
                    seleccionados.append(todos_aliados[idx])
                    print(f"{todos_aliados[idx].nombre} añadido al equipo.")
                elif todos_aliados[idx] in seleccionados:
                    print("Ese aliado ya está seleccionado.")
                else:
                    print("Número inválido.")
            except (ValueError, IndexError):
                print("Entrada inválida. Introduce un número.")
        todos_aliados = seleccionados

    enemigos_originales = [e for e in enemigos if e.hp > 0]
    if not enemigos_originales:
        return True

    print_slow(f"\n{Colors.RED}⚔️ ¡COMBATE! ⚔️{Colors.RESET}")
    for e in enemigos_originales:
        print_slow(e.desc)
        jugador.registrar_enemigo(e)

    parser = MagicParser(jugador.palabras_conocidas)
    turno = 1

    def registrar_pendiente(palabra, pista, nivel_req=1, mp_req=0):
        jugador.registrar_palabra_pendiente(palabra, pista, nivel_req, mp_req)

    aliados_vivos = [a for a in todos_aliados if a.hp > 0]
    enemigos_vivos = [e for e in enemigos_originales]

    # ========================================================================
    # 2. BUCLE PRINCIPAL DEL COMBATE (CADA RONDA)
    # ========================================================================
    while jugador.hp > 0 and enemigos_vivos:
        # Construir lista de combatientes con velocidad efectiva
        combatientes = [("jugador", jugador, jugador.velocidad_efectiva())]
        for a in aliados_vivos:
            combatientes.append(("aliado", a, a.velocidad_efectiva()))
        for e in enemigos_vivos:
            combatientes.append(("enemigo", e, e.velocidad_efectiva()))
        combatientes.sort(key=lambda x: x[2], reverse=True)
        if len(combatientes) > 1 and combatientes[0][2] == combatientes[1][2]:
            random.shuffle(combatientes[:2])

        print(f"\n{Colors.YELLOW}--- Turno {turno} (Orden por velocidad) ---{Colors.RESET}")

        for tipo, entidad, _ in combatientes:
            if jugador.hp <= 0 or not enemigos_vivos:
                break

            # ================================================================
            # 2.1 TURNO DEL JUGADOR
            # ================================================================
            if tipo == "jugador":
                print("\n" + Colors.CYAN + "▶ TU TURNO" + Colors.RESET)
                if jugador.no_cantico_next_turn:
                    print_slow(Colors.RED + "Estás debilitado por la invocación y no puedes lanzar cánticos este turno." + Colors.RESET)
                    jugador.no_cantico_next_turn = False
                    while True:
                        accion = input(Colors.CYAN + "\nOpciones: 1 [atacar], 2 [usar objeto], 3 [grimorio] o 4 [huir] " + Colors.RESET).strip().lower()
                        if accion in ["1", "atacar", "2", "usar objeto", "3", "grimorio", "4", "huir"]:
                            break
                        print_slow("Opción no válida.")
                else:
                    jugador.estado()
                    if aliados_vivos:
                        print("Aliados:")
                        for i, a in enumerate(aliados_vivos):
                            print(f"  A{i+1}. {a.estado()}")
                    print("Enemigos:")
                    for i, e in enumerate(enemigos_vivos):
                        print(f"  {i+1}. {e.estado()}")
                    print("\nOpciones: [escribir cántico] | 1 [atacar] | 2 [curar] | 3 [usar objeto] | 4 [grimorio] | 5 [huir]")
                    accion = input(Colors.CYAN + "¿Qué haces? > " + Colors.RESET).strip().lower()

                # --- Ataque físico ---
                if accion == "atacar" or accion == "1":
                    dano_base = (jugador.arma["dano_base"] + jugador.nivel // 2) + (jugador.max_mp // 10)
                    if jugador.buff_infusion:
                        dano_total = dano_base + jugador.buff_infusion["dano_extra"]
                        tipo_elem = jugador.buff_infusion["elemento"]
                        es_magico = True
                        penetracion = 0
                        jugador.buff_infusion["duracion"] -= 1
                        if jugador.buff_infusion["duracion"] <= 0:
                            jugador.buff_infusion = None
                        if hasattr(jugador, 'buff_infusion_velocidad') and jugador.buff_infusion_velocidad:
                            jugador.buff_velocidad += jugador.buff_infusion_velocidad
                            print_slow(Colors.CYAN + f"La infusión aumenta tu velocidad en {jugador.buff_infusion_velocidad} este turno." + Colors.RESET)
                            jugador.buff_infusion_velocidad = 0
                        print_slow(Colors.CYAN + f"Atacas con arma infundida de {tipo_elem}." + Colors.RESET)
                    else:
                        dano_total = dano_base
                        tipo_elem = "fisico"
                        es_magico = False
                        penetracion = 0
                    print("Elige objetivo enemigo:")
                    for i, e in enumerate(enemigos_vivos):
                        print(f"{i+1}. {e.nombre} (HP: {e.hp})")
                    try:
                        idx = int(input("Número: ")) - 1
                        objetivo = enemigos_vivos[idx]
                    except:
                        objetivo = enemigos_vivos[0]

                    if not objetivo.inmortalidad:
                        if hasattr(jugador, 'estados') and "cegado" in jugador.estados:
                            if random.random() < 0.3:  # 30% de fallo
                                print_slow(Colors.MAGENTA + f"{jugador.nombre} está cegado y falla el ataque." + Colors.RESET)
                                continue  # saltar el ataque
                        dano = calcular_dano(dano_total, tipo_elem, objetivo, es_magico, penetracion, jugador.mp, jugador.max_mp, jugador)
                        objetivo.hp -= dano
                        print_slow(f"Atacas a {objetivo.nombre} y causas {dano} de daño.")
                    else:
                        print_slow(Colors.RED + f"{objetivo.nombre} no sinte daño alguno." + Colors.RESET)
                    pausa()
                    enemigos_vivos = [e for e in enemigos_vivos if e.hp > 0]
                    continue

                # --- Curación básica (sano) ---
                elif accion == "curar" or accion == "2":
                    if "sano" in jugador.palabras_conocidas and jugador.mp >= 5:
                        cura = random.randint(15, 25)
                        jugador.hp = min(jugador.max_hp, jugador.hp + cura)
                        jugador.mp -= 5
                        print_slow(Colors.GREEN + f"✨ Te curas {cura} HP." + Colors.RESET)
                    else:
                        print_slow(Colors.RED + "No puedes curarte (falta 'sano' o MP)." + Colors.RESET)
                    pausa()
                    continue

                # --- Usar objeto ---
                elif accion == "usar objeto" or accion == "3":
                    if not jugador.inventario:
                        print_slow("No tienes objetos.")
                    elif "pocion_mp" in jugador.inventario:
                        jugador.inventario.remove("pocion_mp")
                        jugador.mp = min(jugador.max_mp, jugador.mp + 15)
                        print_slow(Colors.GREEN + "Usas poción de MP. +15 MP." + Colors.RESET)
                    else:
                        print_slow("No hay objetos útiles.")
                    pausa()
                    continue

                # --- Grimorio ---
                elif accion == "grimorio" or accion == "4":
                    mostrar_grimorio(jugador)
                    continue

                # --- Huir ---
                elif accion == "huir" or accion ==  "5":
                    if random.random() < 0.4:
                        print_slow("Escapas del combate.")
                        jugador.reset_temporary_buffs()
                        for a in aliados_vivos:
                            if hasattr(a, 'reset_temporary_buffs'):
                                a.reset_temporary_buffs()
                        return "huida"
                    else:
                        print_slow("No puedes huir. Pierdes el turno.")
                        pausa()
                        continue

                # --- Lanzar cántico ---
                else:
                    resultado, error = parser.parsear_cantico(accion, jugador, registrar_pendiente)
                    if resultado is None:
                        print_slow(Colors.RED + f"Error: {error}" + Colors.RESET)
                        pausa()
                        continue

                    # ---- Invocación ----
                    if resultado.get("es_invocacion", False):
                        if not jugador.puede_invocar():
                            print_slow(Colors.RED + f"No puedes invocar más. Ya tienes {jugador.invocaciones_activas} invocaciones activas." + Colors.RESET)
                            pausa()
                            continue
                        inv_data = resultado["invocacion_data"]
                        aliado_invocado = Ally(inv_data)
                        aliado_invocado.duracion_invocacion = inv_data["duracion"]
                        aliado_invocado.invocador = jugador
                        jugador.incrementar_invocacion()
                        if "costo_adicional" in resultado:
                            if not jugador.aplicar_costo_adicional(resultado["costo_adicional"]):
                                return "derrota"
                        if jugador.mp < resultado["mp_cost"] and resultado["tiene_deus"]:
                            print_slow("MP insuficiente para la invocación.")
                            pausa()
                            continue
                        jugador.mp = max(0, jugador.mp - resultado["mp_cost"])
                        aliados_vivos.append(aliado_invocado)
                        print_slow(Colors.CYAN + f"¡Has invocado a {aliado_invocado.nombre}! Tendrá {aliado_invocado.duracion_invocacion} turnos de duración." + Colors.RESET)
                        pausa()
                        continue

                    # ---- Infusión (centi) ----
                    if resultado.get("es_infusion", False):
                        elemento = resultado["elemento"]
                        dano_extra = resultado["dano"] // 2
                        jugador.buff_infusion = {"elemento": elemento, "dano_extra": dano_extra, "duracion": resultado.get("infusion_duracion", 3)}
                        jugador.buff_infusion_velocidad = resultado["velocidad"]
                        if jugador.mp < resultado["mp_cost"] and resultado["tiene_deus"]:
                            print_slow("MP insuficiente para la infusión.")
                            pausa()
                            continue
                        jugador.mp = max(0, jugador.mp - resultado["mp_cost"])
                        print_slow(Colors.CYAN + f"Infundes tu arma con {elemento}. Los próximos {jugador.buff_infusion['duracion']} ataques físicos harán daño elemental extra." + Colors.RESET)
                        if resultado["velocidad"] != 0:
                            print_slow(Colors.CYAN + f"La infusión también afecta tu velocidad (+{resultado['velocidad']} en el próximo ataque)." + Colors.RESET)
                        pausa()
                        continue

                    # ---- Buff de solo defensa (clipeus) ----
                    if resultado.get("es_buff", False):
                        if resultado["alcance"] == "self":
                            objetivos = [jugador]
                        elif resultado["alcance"] == "todos" or "omnis" in resultado["nombre_hechizo"] or "globo" in resultado["nombre_hechizo"] or "corona" in resultado["nombre_hechizo"]:
                            objetivos = [jugador] + aliados_vivos
                        else:
                            opciones = [("Jugador", jugador)] + [(f"Aliado {i+1}", a) for i, a in enumerate(aliados_vivos)]
                            print("Elige un aliado (o a ti mismo):")
                            for j, (nom, obj) in enumerate(opciones):
                                print(f"{j+1}. {nom} - {obj.nombre} (HP: {obj.hp})")
                            try:
                                idx = int(input("Número: ")) - 1
                            except:
                                idx = 0
                            if 0 <= idx < len(opciones):
                                objetivos = [opciones[idx][1]]
                            else:
                                objetivos = [jugador]
                        if "costo_adicional" in resultado:
                            costo = resultado["costo_adicional"]
                            if not jugador.aplicar_costo_adicional(costo):
                                return "derrota"
                        if jugador.mp < resultado["mp_cost"] and resultado["tiene_deus"]:
                            print_slow(Colors.RED + f"MP insuficiente. Necesitas {resultado['mp_cost']} MP." + Colors.RESET)
                            pausa()
                            continue
                        jugador.mp = max(0, jugador.mp - resultado["mp_cost"])
                        for obj in objetivos:
                            aplicar_efectos(resultado["efectos"], obj, True, jugador, aliados_vivos, enemigos_vivos)
                        print_slow(Colors.CYAN + f"Usas '{resultado['nombre_hechizo']}' para proteger a tus aliados." + Colors.RESET)
                        pausa()
                        continue

                    # ---- Instakill ----
                    if resultado.get("tipo") == "muerte" and resultado.get("dano") == 9999:
                        for i, e in enumerate(enemigos_vivos[:]):
                            if not e.inmortalidad:
                                print_slow(Colors.RED + f"¡{e.nombre} es aniquilado por el poder del silencio!" + Colors.RESET)
                                e.hp = 0
                                enemigos_vivos.pop(i)
                            else:
                                print_slow(Colors.RED + f"¡{e.nombre} no puede ser aniquilado por el poder del silencio!" + Colors.RESET)
                        pausa()
                        continue

                    # ---- Combinación especial ----
                    if resultado.get("es_combinacion_especial", False):
                        if "costo_adicional" in resultado:
                            if not jugador.aplicar_costo_adicional(resultado["costo_adicional"]):
                                return "derrota"
                        if jugador.mp < resultado["mp_cost"] and resultado["nombre_hechizo"] not in ["sano omnis deus stellam", "perditio deus sanctum"]:
                            print_slow("MP insuficiente.")
                            pausa()
                            continue
                        jugador.mp = max(0, jugador.mp - resultado["mp_cost"])
                        if "invocacion" in resultado:
                            inv_name = resultado["invocacion"]
                            inv_data = cargar_invocaciones().get(inv_name)
                            if inv_data:
                                if jugador.puede_invocar():
                                    aliado_invocado = Ally(inv_data)
                                    aliado_invocado.duracion_invocacion = inv_data.get("duracion_base", 3)
                                    aliado_invocado.invocador = jugador
                                    jugador.incrementar_invocacion()
                                    aliados_vivos.append(aliado_invocado)
                                    print_slow(Colors.CYAN + f"¡{resultado['nombre_hechizo']} invoca a {aliado_invocado.nombre}!" + Colors.RESET)
                                else:
                                    print_slow(Colors.RED + f"No puedes invocar más. Ya tienes {jugador.invocaciones_activas} invocaciones." + Colors.RESET)
                        for ef in resultado["efectos"]:
                            aplicar_efectos([ef], jugador, True, jugador, aliados_vivos, enemigos_vivos)
                        pausa()
                        continue

                    # ---- Hechizo normal (daño o curación) ----
                    jugador.aprender_cantico(resultado["nombre_hechizo"], {
                        "mp_cost": resultado["mp_cost"], "dano": resultado["dano"],
                        "tipo": resultado["tipo"], "alcance": resultado["alcance"]
                    })
                    if jugador.mp < resultado["mp_cost"] and resultado["tiene_deus"]:
                        print_slow(Colors.RED + f"MP insuficiente. Necesitas {resultado['mp_cost']} MP." + Colors.RESET)
                        pausa()
                        continue
                    jugador.mp = max(0, jugador.mp - resultado["mp_cost"])
                    if resultado["velocidad"] != 0:
                        jugador.buff_velocidad += resultado["velocidad"]
                        print_slow(Colors.CYAN + f"El cántico modifica tu velocidad temporalmente ({resultado['velocidad']:+.0f})." + Colors.RESET)

                    es_apoyo = (resultado["tipo"] == "curacion")

                    if es_apoyo:
                        # === CURACIÓN ===
                        if resultado.get("tiene_poli", False):
                            total_opciones = 1 + len(aliados_vivos)
                            if total_opciones < 2:
                                print("No hay suficientes objetivos (mínimo 2).")
                                pausa()
                                continue
                            print("Selecciona hasta 4 aliados (mínimo 2):")
                            opciones = [("Jugador", jugador)] + [(f"Aliado {i+1}", a) for i, a in enumerate(aliados_vivos)]
                            for j, (nom, obj) in enumerate(opciones):
                                print(f"{j+1}. {nom} - {obj.nombre} (HP: {obj.hp})")
                            seleccion = input("Números separados por espacio: ").split()
                            indices = [int(s)-1 for s in seleccion if s.isdigit()]
                            if len(indices) < 2:
                                print("Debes elegir al menos 2 objetivos.")
                                pausa()
                                continue
                            if len(indices) > 4:
                                indices = indices[:4]
                            objetivos = [opciones[i][1] for i in indices if 0 <= i < len(opciones)]
                            coste_extra = resultado["mp_cost"] * (len(objetivos) - 1) // 2

                            if "costo_adicional" in resultado:
                                costo = resultado["costo_adicional"]
                                if not jugador.aplicar_costo_adicional(costo):
                                    return "derrota"
                                
                            if jugador.mp < coste_extra and resultado["tiene_deus"]:
                                print("MP insuficiente para tantos objetivos.")
                                pausa()
                                continue
                            jugador.mp = max(0, jugador.mp - coste_extra)
                        elif resultado["alcance"] == "todos" or "omnis" in resultado["nombre_hechizo"] or "globo" in resultado["nombre_hechizo"] or "corona" in resultado["nombre_hechizo"]:
                            objetivos = [jugador] + aliados_vivos
                        else:
                            print("Elige un aliado (o a ti mismo):")
                            opciones = [("Jugador", jugador)] + [(f"Aliado {i+1}", a) for i, a in enumerate(aliados_vivos)]
                            for j, (nom, obj) in enumerate(opciones):
                                print(f"{j+1}. {nom} - {obj.nombre} (HP: {obj.hp})")
                            try:
                                idx = int(input("Número: ")) - 1
                            except:
                                idx = 0
                            if idx == 0:
                                objetivos = [jugador]
                            else:
                                objetivos = [aliados_vivos[idx-1] if idx-1 < len(aliados_vivos) else jugador]
                        dano = resultado["dano"]
                        for obj in objetivos:
                            for ef in resultado["efectos"]:
                                if ef.get("tipo") == "robo_vida":
                                    dano += ef.get("valor", 0)
                                if ef.get("tipo") == "caotico" and random.random() < 0.33:
                                    dano *= 2
                                    print_slow(Colors.MAGENTA + "¡El caos multiplica el daño x2!" + Colors.RESET)
                                if ef["tipo"] not in ["penetra", "robo_vida"]:
                                    aplicar_efectos([ef], objetivo, False, jugador, aliados_vivos, enemigos_vivos)
                            
                            cura = dano
                            obj.hp = min(obj.max_hp, obj.hp + cura)
                            print_slow(Colors.GREEN + f"{resultado['nombre_hechizo']} cura a {obj.nombre} por {cura} HP." + Colors.RESET)
                    else:
                        # === DAÑO ===
                        if resultado.get("tiene_poli", False):
                            if len(enemigos_vivos) < 2:
                                print("No hay suficientes enemigos (mínimo 2).")
                                pausa()
                                continue
                            print("Selecciona hasta 4 enemigos (mínimo 2):")
                            for j, e in enumerate(enemigos_vivos):
                                print(f"{j+1}. {e.nombre} (HP: {e.hp})")
                            seleccion = input("Números separados por espacio: ").split()
                            indices = [int(s)-1 for s in seleccion if s.isdigit()]
                            if len(indices) < 2:
                                print("Debes elegir al menos 2 enemigos.")
                                pausa()
                                continue
                            if len(indices) > 4:
                                indices = indices[:4]
                            objetivos = [enemigos_vivos[i] for i in indices if 0 <= i < len(enemigos_vivos)]
                            coste_extra = resultado["mp_cost"] * (len(objetivos) - 1) // 2
                            if "costo_adicional" in resultado:
                                costo = resultado["costo_adicional"]
                                if not jugador.aplicar_costo_adicional(costo):
                                    return "derrota"
                            if jugador.mp < coste_extra and resultado["tiene_deus"]:
                                print("MP insuficiente para tantos objetivos.")
                                pausa()
                                continue
                            jugador.mp = max(0, jugador.mp - coste_extra)
                        elif resultado["alcance"] == "todos" or "omnis" in resultado["nombre_hechizo"] or "globo" in resultado["nombre_hechizo"] or "corona" in resultado["nombre_hechizo"]:
                            objetivos = enemigos_vivos
                        else:
                            print("Elige un enemigo:")
                            for j, e in enumerate(enemigos_vivos):
                                print(f"{j+1}. {e.nombre} (HP: {e.hp})")
                            try:
                                idx = int(input("Número: ")) - 1
                            except:
                                idx = 0
                            objetivos = [enemigos_vivos[idx] if 0 <= idx < len(enemigos_vivos) else enemigos_vivos[0]]

                        penetracion = 0
                        robo_vida = 0
                        multiplicador_caos = 1
                        for ef in resultado["efectos"]:
                            if ef.get("tipo") == "penetra":
                                penetracion = max(penetracion, ef.get("valor", 0))
                            if ef.get("tipo") == "robo_vida":
                                robo_vida = ef.get("valor", 0)
                            if ef.get("tipo") == "caotico" and random.random() < 0.33:
                                multiplicador_caos = 2
                                print_slow(Colors.MAGENTA + "¡El caos multiplica el daño x2!" + Colors.RESET)
                        for objetivo in objetivos:
                            if not objetivo.inmortalidad:
                                dano = calcular_dano(resultado["dano"] * multiplicador_caos, resultado["tipo"], objetivo, True, penetracion, jugador.mp, jugador.max_mp, jugador)
                                if hasattr(jugador, 'estados') and "cegado" in jugador.estados:
                                    if random.random() < 0.3:  # 30% de fallo
                                        print_slow(Colors.MAGENTA + f"{jugador.nombre} está cegado y falla el ataque." + Colors.RESET)
                                        continue  # saltar el ataque
                                if objetivo.debilidad != "ninguna" and resultado["tipo"] == objetivo.debilidad:
                                    dano = int(dano * 1.5)
                                    jugador.registrar_debilidad(objetivo.nombre, resultado["tipo"])
                                    print_slow(Colors.GREEN + "¡Debilidad elemental! Daño aumentado." + Colors.RESET)
                                if hasattr(objetivo, 'escudo_hp') and objetivo.escudo_hp > 0:
                                    absorbido = min(dano, objetivo.escudo_hp)
                                    objetivo.escudo_hp -= absorbido
                                    dano -= absorbido
                                    print_slow(f"El escudo de {objetivo.nombre} absorbe {absorbido} de daño.")
                                objetivo.hp -= dano
                                print_slow(f"{resultado['nombre_hechizo']} causa {dano} de daño a {objetivo.nombre}.")
                                if robo_vida > 0:
                                    curacion = int(dano * robo_vida / 100)
                                    jugador.hp = min(jugador.max_hp, jugador.hp + curacion)
                                    print_slow(Colors.GREEN + f"Robas {curacion} HP de {objetivo.nombre}." + Colors.RESET)
                                # Aplicar efectos secundarios (estados, etc.)
                                for ef in resultado["efectos"]:
                                    if ef["tipo"] not in ["penetra", "robo_vida"]:
                                        aplicar_efectos([ef], objetivo, False, jugador, aliados_vivos, enemigos_vivos)
                            else:
                                print_slow(Colors.RED + f"{objetivo.nombre} no sinte daño alguno." + Colors.RESET)

                    enemigos_vivos = [e for e in enemigos_vivos if e.hp > 0]
                    aliados_vivos = [a for a in aliados_vivos if a.hp > 0]
                    pausa()

            # ================================================================
            # 2.2 TURNO DEL ALIADO
            # ================================================================
            elif tipo == "aliado":
                aliado:Ally = entidad
                print(f"\n{Colors.CYAN}▶ TURNO DE {aliado.nombre}{Colors.RESET}")
                # Decidir acción: 80% de lanzar hechizo si tiene MP
                if (aliado.canticos_conocidos or aliado.palabras_conocidas) and aliado.mp >= 5 and random.random() < 0.8:
                    if aliado.canticos_conocidos and random.random() < 0.6:
                        cantico_str = random.choice(aliado.canticos_conocidos)
                    else:
                        cantico_str = aliado.generar_cantico_aleatorio()
                        if cantico_str is None and aliado.canticos_conocidos:
                            cantico_str = random.choice(aliado.canticos_conocidos)
                    if cantico_str:
                        hechizo, _ = parser.parsear_cantico(cantico_str, aliado, None)
                        if hechizo and aliado.mp >= hechizo["mp_cost"]:
                            aliado.mp -= hechizo["mp_cost"]
                            # Invocación del aliado
                            if hechizo.get("es_invocacion", False):
                                if not aliado.puede_invocar():
                                    print_slow(Colors.RED + f"{aliado.nombre} no puede invocar más. Ya tiene {aliado.invocaciones_activas} invocaciones." + Colors.RESET)
                                    pausa()
                                    continue
                                inv_data = hechizo["invocacion_data"]
                                nuevo_aliado = Ally(inv_data)
                                nuevo_aliado.duracion_invocacion = inv_data.get("duracion_base", 3)
                                nuevo_aliado.invocador = aliado
                                aliado.incrementar_invocacion()
                                if "costo_adicional" in hechizo:
                                    if hasattr(aliado, 'aplicar_costo_adicional'):
                                        if not aliado.aplicar_costo_adicional(hechizo["costo_adicional"]):
                                            print_slow(f"{aliado.nombre} no pudo completar la invocación.")
                                            continue
                                aliados_vivos.append(nuevo_aliado)
                                print_slow(Colors.CYAN + f"{aliado.nombre} invoca a {nuevo_aliado.nombre}!" + Colors.RESET)
                                pausa()
                                continue
                            # Hechizo normal del aliado
                            objetivos_validos = obtener_objetivos_segun_hechizo(hechizo, aliados_vivos, enemigos_vivos, jugador)
                            if objetivos_validos:
                                es_apoyo = (hechizo["tipo"] == "curacion" or hechizo.get("es_buff", False))
                                if es_apoyo and not (hechizo["alcance"] == "todos" or "omnis" in hechizo["nombre_hechizo"]):
                                    if len(objetivos_validos) > 1:
                                        objetivo = min(objetivos_validos, key=lambda x: x.hp / x.max_hp)
                                        objetivos = [objetivo]
                                    else:
                                        objetivos = objetivos_validos
                                else:
                                    objetivos = objetivos_validos
                                for obj in objetivos:
                                    if hechizo["tipo"] == "curacion":
                                        dano = hechizo["dano"]
                                        for ef in hechizo["efectos"]:
                                            if ef.get("tipo") == "robo_vida":
                                                dano += ef.get("valor", 0)
                                            if ef.get("tipo") == "caotico" and random.random() < 0.33:
                                                dano *= 2
                                                print_slow(Colors.MAGENTA + "¡El caos multiplica el daño x2!" + Colors.RESET)
                                            if ef["tipo"] not in ["penetra", "robo_vida"]:
                                                aplicar_efectos([ef], objetivo, False, jugador, aliados_vivos, enemigos_vivos)
                                        cura = dano
                                        obj.hp = min(obj.max_hp, obj.hp + cura)
                                        print_slow(f"{aliado.nombre} cura a {obj.nombre} por {cura} HP.")
                                    elif es_apoyo:
                                        aplicar_efectos(hechizo["efectos"], obj, False, jugador, aliados_vivos, enemigos_vivos)
                                        print_slow(f"{aliado.nombre} aplica '{hechizo['nombre_hechizo']}' sobre {obj.nombre}.")
                                    else:
                                        if not obj.inmortalidad:
                                            dano = calcular_dano(hechizo["dano"], hechizo["tipo"], obj, True, 0, aliado.mp, aliado.max_mp)
                                            obj.hp -= dano
                                            print_slow(f"{aliado.nombre} lanza '{hechizo['nombre_hechizo']}' contra {obj.nombre} y causa {dano} de daño.")
                                            for ef in hechizo["efectos"]:
                                                if ef["tipo"] not in ["penetra", "robo_vida"]:
                                                    aplicar_efectos([ef], obj, False, jugador, aliados_vivos, enemigos_vivos)
                                        else:
                                            print_slow(Colors.RED + f"{objetivo.nombre} no sinte daño alguno." + Colors.RESET)
                                enemigos_vivos = [e for e in enemigos_vivos if e.hp > 0]
                                aliados_vivos = [a for a in aliados_vivos if a.hp > 0]
                                pausa()
                                continue
                # Ataque físico si no lanzó hechizo
                if enemigos_vivos:
                    objetivo = random.choice(enemigos_vivos)
                    dano = aliado.ataque_basico(objetivo)
                    if aliado.buff_infusion:
                        dano_total = dano + aliado.buff_infusion["dano_extra"]
                        tipo_elem = aliado.buff_infusion["elemento"]
                        es_magico = True
                        penetracion = 0
                        aliado.buff_infusion["duracion"] -= 1
                        if aliado.buff_infusion["duracion"] <= 0:
                            aliado.buff_infusion = None
                        if hasattr(aliado, 'buff_infusion_velocidad') and aliado.buff_infusion_velocidad:
                            aliado.buff_velocidad += aliado.buff_infusion_velocidad
                            print_slow(Colors.CYAN + f"La infusión aumenta tu velocidad en {aliado.buff_infusion_velocidad} este turno." + Colors.RESET)
                            aliado.buff_infusion_velocidad = 0
                        print_slow(Colors.CYAN + f"Atacas con arma infundida de {tipo_elem}." + Colors.RESET)
                        aplicar_efectos(aliado.buff_infusion["efecto"], aliado, False, jugador, aliados_vivos, enemigos_vivos)
                    else:
                        dano_total = dano
                        tipo_elem = "fisico"
                        es_magico = False
                        penetracion = 0
                    if not objetivo.inmortalidad:
                        if hasattr(aliado, 'estados') and "cegado" in aliado.estados:
                            if random.random() < 0.3:  # 30% de fallo
                                print_slow(Colors.MAGENTA + f"{aliado.nombre} está cegado y falla el ataque." + Colors.RESET)
                                continue  # saltar el ataque
                        dano = calcular_dano(dano_total, tipo_elem, objetivo, es_magico, penetracion, aliado.mp, aliado.max_mp, aliado)
                        objetivo.hp -= dano
                        print_slow(f"{aliado.nombre} ataca a {objetivo.nombre} y causa {dano} de daño.")
                    else:
                        print_slow(Colors.RED + f"{objetivo.nombre} no sinte daño alguno." + Colors.RESET)
                    enemigos_vivos = [e for e in enemigos_vivos if e.hp > 0]
                aliado.actualizar_estados()
                pausa()

            # ================================================================
            # 2.3 TURNO DEL ENEMIGO
            # ================================================================
            elif tipo == "enemigo":
                enemigo:Enemy = entidad
                print(f"\n{Colors.RED}▶ TURNO DE {enemigo.nombre}{Colors.RESET}")
                if enemigo.nombre == "Sombra Oscura":
                    if enemigo.max_mp < jugador.max_mp and enemigo.max_hp < jugador.max_hp:
                        enemigo.max_mp = jugador.max_mp
                        enemigo.mp = jugador.max_mp
                        enemigo.hp = jugador.max_hp
                        enemigo.max_hp = jugador.max_hp
                    enemigo.canticos_usados = list(jugador.canticos_conocidos.keys())

                if enemigo.canticos_usados and enemigo.mp >= 5 and random.random() < 0.8:
                    if random.random() < 0.6:
                        hechizo = enemigo.lanzar_hechizo(jugador, parser, None, registrar_pendiente)
                    else:
                        cantico = enemigo.generar_cantico_aleatorio(jugador)
                        hechizo = enemigo.lanzar_hechizo(jugador, parser, cantico, registrar_pendiente)
                    if hechizo:
                        jugador.registrar_tecnica(enemigo.nombre, hechizo["nombre_hechizo"])
                        # Invocación del enemigo
                        if hechizo.get("es_invocacion", False):
                            if not enemigo.puede_invocar():
                                print_slow(Colors.RED + f"{enemigo.nombre} no puede invocar más. Ya tiene {enemigo.invocaciones_activas} invocaciones." + Colors.RESET)
                                pausa()
                                continue
                            inv_data = hechizo["invocacion_data"]
                            nuevo_enemigo = Enemy(inv_data)
                            nuevo_enemigo.duracion_invocacion = inv_data.get("duracion_base", 3)
                            nuevo_enemigo.invocador = enemigo
                            enemigo.incrementar_invocacion()
                            if "costo_adicional" in hechizo:
                                if hasattr(enemigo, 'aplicar_costo_adicional'):
                                    if not enemigo.aplicar_costo_adicional(hechizo["costo_adicional"]):
                                        print_slow(f"{enemigo.nombre} no pudo completar la invocación.")
                                        continue
                            enemigos_vivos.append(nuevo_enemigo)
                            print_slow(Colors.RED + f"{enemigo.nombre} invoca a {nuevo_enemigo.nombre}!" + Colors.RESET)
                            pausa()
                            continue
                        es_apoyo = (hechizo["tipo"] == "curacion" or hechizo.get("es_buff", False))
                        if es_apoyo:
                            candidatos = [e for e in enemigos_vivos if e.hp > 0]
                            if candidatos:
                                if hechizo["alcance"] == "todos" or "omnis" in hechizo["nombre_hechizo"]:
                                    objetivos = candidatos
                                else:
                                    if hechizo["tipo"] == "curacion":
                                        objetivo = min(candidatos, key=lambda x: x.hp / x.max_hp)
                                    else:
                                        objetivo = random.choice(candidatos)
                                    objetivos = [objetivo]
                                if "costo_adicional" in hechizo:
                                    if hasattr(enemigo, 'aplicar_costo_adicional'):
                                        if not enemigo.aplicar_costo_adicional(hechizo["costo_adicional"]):
                                            print_slow(f"{enemigo.nombre} no pudo completar la invocación.")
                                            continue
                                for obj in objetivos:
                                    if hechizo["tipo"] == "curacion":
                                        dano = hechizo["dano"]
                                        for ef in hechizo["efectos"]:
                                            if ef.get("tipo") == "robo_vida":
                                                dano += ef.get("valor", 0)
                                            if ef.get("tipo") == "caotico" and random.random() < 0.33:
                                                dano *= 2
                                                print_slow(Colors.MAGENTA + "¡El caos multiplica el daño x2!" + Colors.RESET)
                                            if ef["tipo"] not in ["penetra", "robo_vida"]:
                                                aplicar_efectos([ef], objetivo, False, jugador, aliados_vivos, enemigos_vivos)
                                        cura = dano
                                        obj.hp = min(obj.max_hp, obj.hp + cura)
                                        print_slow(f"{enemigo.nombre} cura a {obj.nombre} por {cura} HP.")
                                    else:
                                        aplicar_efectos(hechizo["efectos"], obj, False, jugador, aliados_vivos, enemigos_vivos)
                                        print_slow(f"{enemigo.nombre} aplica '{hechizo['nombre_hechizo']}' sobre {obj.nombre}.")
                        else:
                            candidatos = [jugador] + aliados_vivos
                            if candidatos:
                                if hechizo["alcance"] == "todos" or "omnis" in hechizo["nombre_hechizo"]:
                                    objetivos = candidatos
                                else:
                                    objetivo = random.choice(candidatos)
                                    objetivos = [objetivo]
                                penetracion = 0
                                for ef in hechizo.get("efectos", []):
                                    if ef.get("tipo") == "penetra":
                                        penetracion = ef.get("valor", 0)
                                
                                for objetivo in objetivos:
                                    if not objetivo.inmortalidad:
                                        dano = calcular_dano(hechizo["dano"], hechizo["tipo"], objetivo, True, penetracion, enemigo.mp, enemigo.max_mp, enemigo)
                                        if hasattr(enemigo, 'estados') and "cegado" in enemigo.estados:
                                            if random.random() < 0.3:  # 30% de fallo
                                                print_slow(Colors.MAGENTA + f"{enemigo.nombre} está cegado y falla el ataque." + Colors.RESET)
                                                continue  # saltar el ataque
                                        if hasattr(objetivo, 'buff_muro') and objetivo.buff_muro:
                                            reduccion = objetivo.buff_muro["reduccion"]
                                            dano = int(dano * (100 - reduccion) / 100)
                                            print_slow(Colors.CYAN + f"El muro de {objetivo.nombre} reduce el daño un {reduccion}%." + Colors.RESET)
                                        if hasattr(objetivo, 'escudo_hp') and objetivo.escudo_hp > 0:
                                            absorbido = min(dano, objetivo.escudo_hp)
                                            objetivo.escudo_hp -= absorbido
                                            dano -= absorbido
                                            print_slow(Colors.CYAN + f"El escudo de {objetivo.nombre} absorbe {absorbido} de daño." + Colors.RESET)
                                        objetivo.hp -= dano
                                        print_slow(f"{enemigo.nombre} lanza '{hechizo['nombre_hechizo']}' contra {objetivo.nombre} y causa {dano} de daño.")
                                        for ef in hechizo.get("efectos", []):
                                            if ef.get("tipo") == "caotico" and random.random() < 0.33:
                                                dano *= 2
                                                print_slow(Colors.MAGENTA + "¡El caos multiplica el daño x2!" + Colors.RESET)
                                            try:
                                                ef["objetivo"] = "enemigos"
                                            except KeyError:
                                                aplicar_efectos([ef], objetivo, False, jugador, aliados_vivos, enemigos_vivos)
                                    else:
                                        print_slow(Colors.RED + f"{objetivo.nombre} no sinte daño alguno." + Colors.RESET)
                    else:
                        # Ataque físico (si falló lanzamiento)
                        candidatos = [jugador] + aliados_vivos
                        if candidatos:
                            objetivo = random.choice(candidatos)
                            dano_base = enemigo.ataque_basico()
                            if enemigo.buff_infusion:
                                dano_total = dano_base + enemigo.buff_infusion["dano_extra"]
                                tipo_elem = enemigo.buff_infusion["elemento"]
                                es_magico = True
                                penetracion = 0
                                enemigo.buff_infusion["duracion"] -= 1
                                if enemigo.buff_infusion["duracion"] <= 0:
                                    enemigo.buff_infusion = None
                                if hasattr(enemigo, 'buff_infusion_velocidad') and enemigo.buff_infusion_velocidad:
                                    enemigo.buff_velocidad += enemigo.buff_infusion_velocidad
                                    print_slow(Colors.CYAN + f"La infusión aumenta tu velocidad en {enemigo.buff_infusion_velocidad} este turno." + Colors.RESET)
                                    enemigo.buff_infusion_velocidad = 0
                                print_slow(Colors.CYAN + f"Atacas con arma infundida de {tipo_elem}." + Colors.RESET)
                                aplicar_efectos(enemigo.buff_infusion["efecto"], enemigo, False, jugador, aliados_vivos, enemigos_vivos)
                            else:
                                dano_total = dano_base
                                tipo_elem = "fisico"
                                es_magico = False
                                penetracion = 0
                            if not objetivo.inmortalidad:
                                dano = calcular_dano(dano_total, tipo_elem, objetivo, es_magico, penetracion, enemigo.mp, enemigo.max_mp, enemigo)
                                if hasattr(enemigo, 'estados') and "cegado" in enemigo.estados:
                                    if random.random() < 0.3:  # 30% de fallo
                                        print_slow(Colors.MAGENTA + f"{enemigo.nombre} está cegado y falla el ataque." + Colors.RESET)
                                        continue  # saltar el ataque
                                if hasattr(objetivo, 'buff_muro') and objetivo.buff_muro:
                                    reduccion = objetivo.buff_muro["reduccion"]
                                    dano = int(dano * (100 - reduccion) / 100)
                                    print_slow(Colors.CYAN + f"El muro de {objetivo.nombre} reduce el daño un {reduccion}%." + Colors.RESET)
                                if hasattr(objetivo, 'escudo_hp') and objetivo.escudo_hp > 0:
                                    absorbido = min(dano, objetivo.escudo_hp)
                                    objetivo.escudo_hp -= absorbido
                                    dano -= absorbido
                                    print_slow(Colors.CYAN + f"El escudo de {objetivo.nombre} absorbe {absorbido} de daño." + Colors.RESET)
                                objetivo.hp -= dano
                                print_slow(f"{enemigo.nombre} ataca físicamente a {objetivo.nombre} y causa {dano} de daño.")
                            else:
                                print_slow(Colors.RED + f"{objetivo.nombre} no sinte daño alguno." + Colors.RESET)
                else:
                    # Ataque físico
                    candidatos = [jugador] + aliados_vivos
                    if candidatos:
                        objetivo = random.choice(candidatos)
                        dano_base = enemigo.ataque_basico()
                        if enemigo.buff_infusion:
                            dano_total = dano_base + enemigo.buff_infusion["dano_extra"]
                            tipo_elem = enemigo.buff_infusion["elemento"]
                            es_magico = True
                            penetracion = 0
                            enemigo.buff_infusion["duracion"] -= 1
                            if enemigo.buff_infusion["duracion"] <= 0:
                                enemigo.buff_infusion = None
                            if hasattr(enemigo, 'buff_infusion_velocidad') and enemigo.buff_infusion_velocidad:
                                enemigo.buff_velocidad += enemigo.buff_infusion_velocidad
                                print_slow(Colors.CYAN + f"La infusión aumenta tu velocidad en {enemigo.buff_infusion_velocidad} este turno." + Colors.RESET)
                                enemigo.buff_infusion_velocidad = 0
                            print_slow(Colors.CYAN + f"Atacas con arma infundida de {tipo_elem}." + Colors.RESET)
                            aplicar_efectos(enemigo.buff_infusion["efecto"], enemigo, False, jugador, aliados_vivos, enemigos_vivos)
                        else:
                            dano_total = dano_base
                            tipo_elem = "fisico"
                            es_magico = False
                            penetracion = 0
                        if not objetivo.inmortalidad: 
                            dano = calcular_dano(dano_total, tipo_elem, objetivo, es_magico, penetracion, enemigo.mp, enemigo.max_mp, enemigo)
                            if hasattr(enemigo, 'estados') and "cegado" in enemigo.estados:
                                if random.random() < 0.3:  # 30% de fallo
                                    print_slow(Colors.MAGENTA + f"{enemigo.nombre} está cegado y falla el ataque." + Colors.RESET)
                                    continue  # saltar el ataque
                            if hasattr(objetivo, 'buff_muro') and objetivo.buff_muro:
                                reduccion = objetivo.buff_muro["reduccion"]
                                dano = int(dano * (100 - reduccion) / 100)
                                print_slow(Colors.CYAN + f"El muro de {objetivo.nombre} reduce el daño un {reduccion}%." + Colors.RESET)
                            if hasattr(objetivo, 'escudo_hp') and objetivo.escudo_hp > 0:
                                absorbido = min(dano, objetivo.escudo_hp)
                                objetivo.escudo_hp -= absorbido
                                dano -= absorbido
                                print_slow(Colors.CYAN + f"El escudo de {objetivo.nombre} absorbe {absorbido} de daño." + Colors.RESET)
                            objetivo.hp -= dano
                            print_slow(f"{enemigo.nombre} ataca físicamente a {objetivo.nombre} y causa {dano} de daño.")
                        else:
                            print_slow(Colors.RED + f"{objetivo.nombre} no sinte daño alguno." + Colors.RESET)
                enemigo.actualizar_estados()
                pausa()
                if jugador.hp <= 0:
                    break

        # ========================================================================
        # 3. ACTUALIZACIÓN DE ESTADOS AL FINAL DE CADA RONDA
        # ========================================================================
        jugador.actualizar_estados()
        for a in aliados_vivos:
            a.actualizar_estados()
            if hasattr(a, 'reducir_duracion_invocacion') and a.reducir_duracion_invocacion():
                if a.invocador:
                    a.invocador.decrementar_invocacion()
                aliados_vivos.remove(a)
        for e in enemigos_vivos:
            e.actualizar_estados()
            if hasattr(e, 'reducir_duracion_invocacion') and e.reducir_duracion_invocacion():
                if e.invocador:
                    e.invocador.decrementar_invocacion()
                enemigos_vivos.remove(e)
        if jugador.escudo_duracion > 0:
            jugador.escudo_duracion -= 1
            if jugador.escudo_duracion <= 0:
                jugador.escudo_hp = 0
                print_slow("Tu escudo mágico se disipa.")

        # Procesar santuario (curación al final del turno)
        if hasattr(jugador, 'santuario_activo') and jugador.santuario_activo:
            jugador.santuario_activo["duracion"] -= 1
            cura = jugador.santuario_activo["cura"]
            jugador.hp = min(jugador.max_hp, jugador.hp + cura)
            for a in aliados_vivos:
                a.hp = min(a.max_hp, a.hp + cura)
            print_slow(Colors.GREEN + f"El santuario cura {cura} HP a todos los aliados." + Colors.RESET)
            if jugador.santuario_activo["duracion"] <= 0:
                jugador.santuario_activo = None
                print_slow("El santuario se desvanece.")

        turno += 1

    # ========================================================================
    # 4. RESULTADO DEL COMBATE (VICTORIA O DERROTA)
    # ========================================================================
    if jugador.hp <= 0:
        print_slow(Colors.RED + "Has sido derrotado..." + Colors.RESET)
        perdida_exp = max(1, jugador.exp // 10)
        jugador.exp -= perdida_exp
        print_slow(f"Pierdes {perdida_exp} de experiencia por tu derrota.")
        jugador.hp = jugador.max_hp
        jugador.mp = jugador.max_mp
        jugador.estados.clear()
        jugador.escudo_hp = 0
        jugador.buff_infusion = None
        jugador.buff_muro = None
        jugador.reset_temporary_buffs()
        for a in aliados_vivos:
            if hasattr(a, 'reset_temporary_buffs'):
                a.reset_temporary_buffs()
        print_slow("Regresas a la academia para recuperarte...")
        return "derrota"
    else:
        exp_total = sum(e.exp_base for e in enemigos_originales)
        jugador.exp += exp_total
        print_slow(Colors.GREEN + "¡Venciste a todos los enemigos!" + Colors.RESET)
        print_slow(f"Ganas {exp_total} de experiencia.")
        while jugador.subir_nivel():
            pass
        jugador.hp = min(jugador.max_hp, jugador.hp + 10)
        jugador.mp = min(jugador.max_mp, jugador.mp + 5)
        print_slow("Recuperas 10 HP y 5 MP tras el combate.")
        jugador.reset_temporary_buffs()
        for a in aliados_vivos:
            if hasattr(a, 'reset_temporary_buffs'):
                a.reset_temporary_buffs()
        return True