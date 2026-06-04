"""
automata_parser.py
Parsea archivos .jff de JFLAP y extrae el Autómata Finito NO DETERMINISTA (NFA).
Cada (estado, caracter) mapea a un CONJUNTO de estados destino.
Soporta rangos como [a-z] y [0-9].
"""

import xml.etree.ElementTree as ET
import html


def expandir_simbolo(simbolo):
    """
    Expande un símbolo de rango tipo [a-z] o [0-9] en sus caracteres individuales.

    Parámetros:
        simbolo (str): Símbolo leído del JFF (puede ser un rango).

    Retorna:
        list[str]: Lista de caracteres representados por el símbolo.
    """
    simbolo = html.unescape(simbolo)

    # Detectar rango del tipo [X-Y]
    if (len(simbolo) == 5
            and simbolo[0] == '['
            and simbolo[2] == '-'
            and simbolo[4] == ']'):
        inicio = simbolo[1]
        fin    = simbolo[3]
        return [chr(c) for c in range(ord(inicio), ord(fin) + 1)]

    return [simbolo]


def cargar_automata_nfa(ruta_jff):
    """
    Parsea un archivo .jff de JFLAP y extrae el NFA completo.

    Parámetros:
        ruta_jff (str): Ruta al archivo .jff.

    Retorna:
        tuple: (estado_inicial, estados_finales, transiciones_nfa)
            - estado_inicial   (int)       : ID del estado inicial.
            - estados_finales  (set[int])  : Conjunto de IDs de estados finales.
            - transiciones_nfa (dict)      : {(estado_origen, char) -> set(estados_destino)}
    """
    with open(ruta_jff, 'r', encoding='utf-8') as f:
        contenido = f.read()

    # JFLAP inserta &#13; (CR) en el XML — lo eliminamos antes de parsear
    contenido = contenido.replace('&#13;', '')

    raiz     = ET.fromstring(contenido)
    automaton = raiz.find('automaton')

    estado_inicial   = None
    estados_finales  = set()
    # NFA: un par (estado, char) puede apuntar a VARIOS estados destino
    transiciones_nfa = {}

    # ── Leer estados ─────────────────────────────────────────────────────────
    for state in automaton.findall('state'):
        sid = int(state.get('id'))

        if state.find('initial') is not None:
            estado_inicial = sid

        if state.find('final') is not None:
            estados_finales.add(sid)

    # ── Leer transiciones ────────────────────────────────────────────────────
    for transition in automaton.findall('transition'):
        origen  = int(transition.find('from').text.strip())
        destino = int(transition.find('to').text.strip())
        raw     = transition.find('read').text

        if raw is None:
            raw = ''
        raw = raw.strip()

        for char in expandir_simbolo(raw):
            clave = (origen, char)
            if clave not in transiciones_nfa:
                transiciones_nfa[clave] = set()
            transiciones_nfa[clave].add(destino)

    return estado_inicial, estados_finales, transiciones_nfa


def calcular_clausura_epsilon(estados, transiciones_nfa):
    """
    Calcula la clausura epsilon de un conjunto de estados.
    Es decir, todos los estados alcanzables desde 'estados' sin leer ningún símbolo (transiciones vacías '').

    Parámetros:
        estados (iterable): Conjunto inicial de estados.
        transiciones_nfa (dict): Tabla de transiciones NFA.

    Retorna:
        frozenset[int]: Clausura epsilon de los estados.
    """
    visitados = set(estados)
    cola = list(estados)

    while cola:
        estado = cola.pop()
        destinos = transiciones_nfa.get((estado, ''), set())
        for d in destinos:
            if d not in visitados:
                visitados.add(d)
                cola.append(d)

    return frozenset(visitados)
