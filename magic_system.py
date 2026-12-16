# ============================================================================
# magic_system.py - Sistema de parseo y generación de cánticos mágicos
# ============================================================================

import random
from utils import print_slow, Colors
from data_loader import cargar_palabras, cargar_invocaciones


class MagicParser:
    def __init__(self, palabras_conocidas):
        self.palabras_conocidas = palabras_conocidas
        self.datos = cargar_palabras()
        self.invocaciones = cargar_invocaciones()

    # ------------------------------------------------------------------------
    # MÉTODO PRINCIPAL
    # ------------------------------------------------------------------------
    def parsear_cantico(self, entrada, entidad, registrar_pendiente_callback=None):
        tokens = entrada.strip().lower().split()
        if not tokens:
            return None, "No escribiste nada."
        
        # --------------------------------------------------------------------
        # 0. DETECCIÓN DE CÁNTICO REDUCIDO (personalizado)
        # --------------------------------------------------------------------
        if hasattr(entidad, 'canticos_reducidos') and entrada in entidad.canticos_reducidos:
            # Reemplazar por el cántico original
            entrada_original = entidad.canticos_reducidos[entrada]
            print_slow(Colors.CYAN + f"Usando cántico reducido: '{entrada}' → '{entrada_original}'" + Colors.RESET)
            return self.parsear_cantico(entrada_original, entidad, registrar_pendiente_callback)

        # 1. VALIDACIÓN DE PALABRAS CONOCIDAS
        for token in tokens:
            if token not in self.palabras_conocidas:
                existe = (token in self.datos["elementos"] or
                          token in self.datos["modificadores"] or
                          token in self.datos["formas"])
                if existe and registrar_pendiente_callback:
                    token_data = None
                    for cat in ["elementos", "modificadores", "formas"]:
                        if token in self.datos[cat]:
                            token_data = self.datos[cat][token]
                            break
                    nivel_req = token_data.get("nivel_minimo", 1) if token_data else 1
                    mp_req = token_data.get("mp_minimo", 0) if token_data else 0
                    registrar_pendiente_callback(token, f"Palabra desconocida. Nivel {nivel_req}.", nivel_req, mp_req)
                if not existe:
                    return None, f"'{token}' no es una palabra mágica válida."
                else:
                    return None, f"No conoces '{token}'. Pide explicación a Kael."
            else:
                token_data = None
                for cat in ["elementos", "modificadores", "formas"]:
                    if token in self.datos[cat]:
                        token_data = self.datos[cat][token]
                        break
                if token_data:
                    puede, motivo = entidad.puede_usar_palabra(token, token_data)
                    if not puede:
                        return None, motivo

        # 2. COMBINACIONES ESPECIALES
        entrada_completa = " ".join(tokens)
        combinaciones_especiales = self.datos.get("combinaciones_especiales", {})
        if entrada_completa in combinaciones_especiales:
            combo = combinaciones_especiales[entrada_completa]
            if entidad.mp < combo.get("mp_minimo", combo.get("mp_cost", 0)):
                return None, f"Necesitas {combo.get('mp_minimo', combo.get('mp_cost', 0))} MP."
            resultado = {
                "exito": True,
                "tipo": combo["tipo"],
                "efectos": combo["efectos"],
                "mp_cost": combo["mp_cost"],
                "costo_adicional": combo.get("costo_adicional", {}),
                "invocacion": combo.get("invocacion"),
                "nombre_hechizo": entrada_completa,
                "desc": combo["desc"],
                "es_combinacion_especial": True
            }
            return resultado, None

        # 3. INSTAKILL
        if "nex" in tokens and "letalis" in tokens and "exitium" in tokens:
            combo = self.datos["combinaciones"]["nex letalis exitium"]
            if entidad.nivel < combo["nivel_minimo"]:
                return None, f"Nivel {combo['nivel_minimo']} necesario."
            if entidad.mp < combo.get("mp_minimo", 0):
                return None, f"MP insuficiente ({combo['mp_minimo']})."
            resultado = {
                "exito": True,
                "dano": combo["dano_base"],
                "mp_cost": combo["mp"],
                "alcance": "individual",
                "efectos": [],
                "velocidad": 0,
                "tipo": combo["tipo"],
                "nombre_hechizo": combo["nombre"],
                "desc": combo["desc"],
                "es_instakill": True
            }
            if "costo_adicional" in combo:
                resultado["costo_adicional"] = combo["costo_adicional"]
            return resultado, None

        # 4. INVOCACIÓN
        es_invocacion = "sumos" in tokens
        forma_invocacion = None
        for forma in ["invocare", "potens", "specialis"]:
            if forma in tokens:
                forma_invocacion = forma
                break
        if es_invocacion and forma_invocacion:
            elemento = None
            for tok in tokens:
                if tok in self.datos["elementos"]:
                    elemento = tok
                    break
            if not elemento:
                return None, "Necesitas un elemento para invocar."
            clave_exacta = "_".join(tokens)
            clave_base = f"{elemento}_{forma_invocacion}"
            invoc_data = self.invocaciones.get(clave_exacta) or self.invocaciones.get(clave_base)
            if not invoc_data:
                return None, f"No existe invocación para {clave_base}."
            modificadores = [t for t in tokens if t in self.datos["modificadores"]]
            potencia_mult = 1.0
            duracion_extra = 0
            velocidad_extra = 0
            for mod in modificadores:
                m_data = self.datos["modificadores"][mod]
                if "potencia_mult" in m_data:
                    potencia_mult *= m_data["potencia_mult"]
                if "duracion_extra" in m_data:
                    duracion_extra += m_data["duracion_extra"]
                if "velocidad_extra" in m_data:
                    velocidad_extra += m_data["velocidad_extra"]
            hp_final = int(invoc_data["hp"] * potencia_mult)
            ataque_final = int(invoc_data["ataque_fisico"] * potencia_mult)
            velocidad_final = invoc_data["velocidad"] + velocidad_extra
            duracion_final = invoc_data["duracion_base"] + duracion_extra
            costo_adicional = invoc_data.get("costo_adicional", {}).copy()
            if "costo_adicional" in self.datos["formas"][forma_invocacion]:
                for k, v in self.datos["formas"][forma_invocacion]["costo_adicional"].items():
                    if k in costo_adicional:
                        if isinstance(v, dict):
                            costo_adicional[k].update(v)
                        else:
                            costo_adicional[k] += v
                    else:
                        costo_adicional[k] = v
            mp_cost = invoc_data.get("mp", 20) + self.datos["modificadores"]["sumos"]["mp_extra"]
            for mod in modificadores:
                mp_cost += self.datos["modificadores"][mod].get("mp_extra", 0)
            resultado = {
                "exito": True,
                "es_invocacion": True,
                "invocacion_data": {
                    "nombre": invoc_data["nombre"],
                    "hp": hp_final,
                    "max_hp": hp_final,
                    "mp": invoc_data["mp"],
                    "ataque_fisico": ataque_final,
                    "defensa_fisica": invoc_data["defensa_fisica"],
                    "defensa_magica": invoc_data["defensa_magica"],
                    "velocidad": velocidad_final,
                    "nivel": invoc_data["nivel"],
                    "canticos_conocidos": invoc_data["canticos_conocidos"],
                    "palabras_conocidas": invoc_data["palabras_conocidas"],
                    "duracion": duracion_final,
                    "desc": invoc_data["desc"]
                },
                "mp_cost": mp_cost,
                "costo_adicional": costo_adicional
            }
            return resultado, None

        # 5. CÁNTICO NORMAL (incluye dual y elemento especial "aeternus")
        tiene_dual = "dual" in tokens
        elementos = [t for t in tokens if t in self.datos["elementos"]]
        if not elementos:
            return None, "Un cántico debe contener al menos un elemento mágico."

        # Detectar si el elemento es "aeternus" (tratamiento especial)
        es_aeternus = "aeternus" in elementos
        if es_aeternus and len(elementos) == 1 and not tiene_dual:
            # Caso especial: aeternus como único elemento (efecto de extensión de buffs)
            # Se comporta como un buff sin daño
            modificadores = []
            forma = None
            costo_adicional = {}
            es_infusion = False
            es_buff = True
            tiene_deus = False
            tiene_poli = False
            for tok in tokens:
                if tok in self.datos["modificadores"]:
                    modificadores.append(tok)
                    if tok == "deus":
                        tiene_deus = True
                    if tok == "poli":
                        tiene_poli = True
                    if "costo_adicional" in self.datos["modificadores"][tok]:
                        self._acumular_costo(costo_adicional, self.datos["modificadores"][tok]["costo_adicional"])
                    if self.datos["modificadores"][tok].get("infusion", False):
                        es_infusion = True
                elif tok in self.datos["formas"]:
                    if forma is not None:
                        return None, "Solo una forma por hechizo."
                    forma = tok
                    if "costo_adicional" in self.datos["formas"][tok]:
                        self._acumular_costo(costo_adicional, self.datos["formas"][tok]["costo_adicional"])
            mp_cost = 0
            velocidad = 0
            alcance = "self" if not tiene_poli else "individual"
            efectos = [{"tipo": "extender_duracion", "valor": 2}]
            # Procesar modificadores (pueden añadir velocidad, etc.)
            for mod in modificadores:
                m_data = self.datos["modificadores"][mod]
                if "mp_extra" in m_data:
                    mp_cost += m_data["mp_extra"]
                if "velocidad_extra" in m_data:
                    velocidad += m_data["velocidad_extra"]
                if "alcance" in m_data:
                    alcance = m_data["alcance"]
                # Atributos booleanos (ej. persistente podría aumentar la extensión)
                for key, value in m_data.items():
                    if isinstance(value, bool) and value and key not in ["dual", "infusion", "invocacion", "poli"]:
                        if key == "persistente":
                            # Aumenta la extensión
                            efectos[0]["valor"] += 2
                        else:
                            efectos.append({"tipo": key})
            # Coste MP base (aeternus tiene mp 15)
            mp_cost += 15
            if forma:
                f_data = self.datos["formas"][forma]
                mp_cost += f_data.get("mp_extra", 0)
            if tiene_poli:
                resultado["tiene_poli"] = True
            resultado = {
                "exito": True,
                "dano": 0,
                "mp_cost": mp_cost,
                "alcance": alcance,
                "efectos": efectos,
                "velocidad": velocidad,
                "tipo": "apoyo",
                "nombre_hechizo": " ".join(tokens),
                "es_infusion": False,
                "es_buff": True
            }
            if tiene_poli:
                resultado["tiene_poli"] = True
            if costo_adicional:
                resultado["costo_adicional"] = costo_adicional
            return resultado, None

        # Caso normal o dual
        if tiene_dual and len(elementos) >= 2:
            elem1, elem2 = elementos[0], elementos[1]
            combinacion = f"{elem1} {elem2}"
            if combinacion not in self.datos.get("combinaciones", {}):
                combinacion_inv = f"{elem2} {elem1}"
                if combinacion_inv in self.datos["combinaciones"]:
                    combinacion = combinacion_inv
                else:
                    return None, f"La combinación {elem1} + {elem2} no está definida."
            combo = self.datos["combinaciones"][combinacion]
            if entidad.nivel < combo.get("nivel_minimo", 1):
                return None, f"Nivel {combo['nivel_minimo']} necesario para {combo['nombre']}."
            dano_base = combo["dano_base"]
            tipo_elemento = combo["tipo"]
            elementos_base = [elem1, elem2]
        else:
            elemento_principal = elementos[0]
            base = self.datos["elementos"][elemento_principal]
            dano_base = base["dano_base"]
            tipo_elemento = base["tipo"]
            elementos_base = [elemento_principal]

        # Procesar modificadores y forma
        modificadores = []
        forma = None
        costo_adicional = {}
        es_infusion = False
        es_buff = False
        tiene_deus = False
        tiene_poli = False
        for tok in tokens:
            if tok in self.datos["modificadores"]:
                modificadores.append(tok)
                if tok == "deus":
                    tiene_deus = True
                if tok == "poli":
                    tiene_poli = True
                if "costo_adicional" in self.datos["modificadores"][tok]:
                    self._acumular_costo(costo_adicional, self.datos["modificadores"][tok]["costo_adicional"])
                if self.datos["modificadores"][tok].get("infusion", False):
                    es_infusion = True
            elif tok in self.datos["formas"]:
                if forma is not None:
                    return None, "Solo una forma por hechizo."
                forma = tok
                if "costo_adicional" in self.datos["formas"][tok]:
                    self._acumular_costo(costo_adicional, self.datos["formas"][tok]["costo_adicional"])
        if len(modificadores) > 2:
            return None, "Máximo 2 modificadores."

        dano = dano_base if tipo_elemento != "curacion" else random.randint(15, 25)
        mp_cost = 0
        velocidad = 0
        alcance = "individual"
        efectos = []

        for mod in modificadores:
            m_data = self.datos["modificadores"][mod]
            if "potencia_mult" in m_data:
                dano = int(dano * m_data["potencia_mult"])
            if "mp_extra" in m_data:
                mp_cost += m_data["mp_extra"]
            if "velocidad_extra" in m_data:
                velocidad += m_data["velocidad_extra"]
            if "alcance" in m_data:
                alcance = m_data["alcance"]
            if "penetracion_extra" in m_data:
                efectos.append({"tipo": "penetra", "valor": m_data["penetracion_extra"]})
            if "robo_vida" in m_data:
                efectos.append({"tipo": "robo_vida", "valor": m_data["robo_vida"]})
            # Atributos booleanos
            for key, value in m_data.items():
                if isinstance(value, bool) and value and key not in ["dual", "infusion", "invocacion", "poli"]:
                    efectos.append({"tipo": key})
                    if key == "sagrado":
                        efectos[-1]["valor"] = 20
                    elif key == "renovacion":
                        efectos[-1]["valor"] = 2

        if forma:
            f_data = self.datos["formas"][forma]
            if f_data.get("area", False):
                alcance = "todos"
            if "penetrante" in f_data:
                efectos.append({"tipo": "penetra", "valor": f_data["penetrante"]})
            if f_data.get("defensa", False):
                buff_valor = 20
                buff_duracion = 3
                for mod in modificadores:
                    m_data = self.datos["modificadores"][mod]
                    if mod == "persistente":
                        buff_duracion += 2
                    if "potencia_mult" in m_data:
                        buff_valor = int(buff_valor * m_data["potencia_mult"])
                elementos_resistencia = []
                if tiene_dual and len(elementos_base) >= 2:
                    for e in elementos_base:
                        elem_tipo = self.datos["elementos"][e]["tipo"]
                        elementos_resistencia.append(elem_tipo)
                elementos_resistencia.append(tipo_elemento)
                elementos_resistencia = list(set(elementos_resistencia))
                for elem in elementos_resistencia:
                    efectos.append({"tipo": "buff_defensa_total", "valor": buff_valor, "elemento": elem, "duracion": buff_duracion})
                dano = 0
                alcance = "self"
                es_buff = True
            elif f_data.get("anillo", False):
                efectos.append({"tipo": "anillo", "dano": dano, "cura": dano // 2})
            elif f_data.get("muro", False):
                efectos.append({"tipo": "muro", "reduccion": 30, "duracion": 3})
            if "potencia_mult" in f_data and not es_buff:
                dano = int(dano * f_data["potencia_mult"])
            mp_cost += f_data.get("mp_extra", 0)
            for key, value in f_data.items():
                if isinstance(value, bool) and value:
                    if key == "estelar":
                        efectos.append({"tipo": "dano_todos", "dano_base": dano, "tipo_elemento": "luz"})
                        efectos.append({"tipo": "cura_aliados", "cura_base": dano // 2})
                        alcance = "todos"
                    elif key == "tormenta":
                        efectos.append({"tipo": "dano_todos", "dano_base": dano, "tipo_elemento": "fuego"})
                        efectos.append({"tipo": "dano_todos", "dano_base": dano, "tipo_elemento": "hielo"})
                        efectos.append({"tipo": "dano_todos", "dano_base": dano, "tipo_elemento": "rayo"})
                        alcance = "todos"
                    elif key == "santuario":
                        efectos.append({"tipo": "santuario", "duracion": 3, "cura": 10})
                        alcance = "self"
                    elif key == "abismo":
                        efectos.append({"tipo": "dano_todos", "dano_base": dano, "tipo_elemento": "oscuridad"})
                        efectos.append({"tipo": "escudo", "valor": dano // 2})
                        alcance = "todos"

        if not es_buff:
            if not tiene_dual:
                base = self.datos["elementos"][elementos[0]]
                if "estado" in base:
                    efectos.append({"tipo": "estado", "nombre": base["estado"], "duracion": 3})
                if "penetracion" in base:
                    efectos.append({"tipo": "penetra", "valor": base["penetracion"]})
                if "buff_defensa" in base:
                    efectos.append({"tipo": "buff_defensa", "valor": base["buff_defensa"]})
                if "robo_vida" in base:
                    efectos.append({"tipo": "robo_vida", "valor": base["robo_vida"]})
                if "buff_velocidad" in base:
                    efectos.append({"tipo": "buff_velocidad", "valor": base["buff_velocidad"]})

        if es_infusion:
            infusion_dano_extra = dano // 2
            infusion_duracion = 3
            for mod in modificadores:
                m_data = self.datos["modificadores"][mod]
                if "potencia_mult" in m_data:
                    infusion_dano_extra = int(dano * m_data["potencia_mult"])
                elif mod == "persistente":
                    infusion_duracion += 2
            resultado = {
                "exito": True,
                "dano": infusion_dano_extra,
                "mp_cost": mp_cost,
                "alcance": "self",
                "efectos": efectos,
                "velocidad": velocidad,
                "tipo": tipo_elemento,
                "nombre_hechizo": " ".join(tokens),
                "elemento": elementos[0] if not tiene_dual else "dual",
                "es_infusion": True,
                "infusion_duracion": infusion_duracion
            }
            if costo_adicional:
                resultado["costo_adicional"] = costo_adicional
            return resultado, None

        if tiene_deus:
            if "estado" in costo_adicional:
                if isinstance(costo_adicional["estado"], dict) and costo_adicional["estado"].get("nombre") in ["maldicion", "fragil", "debilitado"]:
                    del costo_adicional["estado"]
            if "hp" in costo_adicional:
                del costo_adicional["hp"]
            if "hp_porcentaje" in costo_adicional:
                del costo_adicional["hp_porcentaje"]
            efectos.append({"tipo": "estado", "nombre": "bendecido", "duracion": 3})
            costo_adicional["mp_total"] = True
            

        dano = max(1, dano) if not es_buff else 0
        mp_cost = max(1, mp_cost)

        resultado = {
            "exito": True,
            "dano": dano,
            "mp_cost": mp_cost,
            "alcance": alcance,
            "efectos": efectos,
            "velocidad": velocidad,
            "tipo": tipo_elemento,
            "nombre_hechizo": " ".join(tokens),
            "es_infusion": False,
            "es_buff": es_buff
        }
        if tiene_dual:
            resultado["es_dual"] = True
        if tiene_deus:
            resultado["tiene_deus"] = True
        else:
            resultado["tiene_deus"] = False
        if tiene_poli:
            resultado["tiene_poli"] = True
        if costo_adicional:
            resultado["costo_adicional"] = costo_adicional
        return resultado, None

    # ------------------------------------------------------------------------
    # AUXILIARES
    # ------------------------------------------------------------------------
    def _acumular_costo(self, acum, nuevo):
        for k, v in nuevo.items():
            if k not in acum:
                acum[k] = v
            else:
                if isinstance(v, int):
                    acum[k] += v
                elif k == "estado":
                    if isinstance(acum[k], dict) and isinstance(v, dict):
                        if v.get("duracion", 0) > acum[k].get("duracion", 0):
                            acum[k] = v
                    else:
                        acum[k] = v
                elif k == "mp_total":
                    acum[k] = True

    def sugerir_cantico(self, elemento_base="ignis"):
        return f"Ejemplo: '{elemento_base} fortis' o 'centi {elemento_base} sagitta'."

    def obtener_descripcion_palabra(self, palabra):
        for categoria in ["elementos", "modificadores", "formas"]:
            if palabra in self.datos[categoria]:
                data = self.datos[categoria][palabra]
                desc = data.get("desc", "")
                nivel = data.get("nivel_minimo", 1)
                return f"{desc} (Nivel {nivel})"
        if palabra in self.datos.get("combinaciones", {}):
            return self.datos["combinaciones"][palabra]["desc"]
        if palabra in self.datos.get("combinaciones_especiales", {}):
            return self.datos["combinaciones_especiales"][palabra]["desc"]
        return "Palabra desconocida"