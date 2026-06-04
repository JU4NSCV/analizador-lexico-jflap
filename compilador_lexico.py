"""
compilador_lexico.py
Compilador léxico que utiliza el Autómata Finito Determinista (DFA) definido en
automataAnidadoFin.jff para tokenizar archivos de código fuente.

Proceso:
  1. Carga el DFA desde el archivo .jff usando automata_parser.py
  2. Para cada archivo de prueba, aplica el algoritmo de tokenización con maximal munch
  3. Genera un archivo de resultados con columnas: N° LÍNEA | TOKEN | LEXEMA
"""

import os
import re
from automata_parser import cargar_automata_nfa, calcular_clausura_epsilon


# ══════════════════════════════════════════════════════════════════════════════
# MAPEO: estado_final -> nombre del TOKEN
# Basado en el análisis del automataAnidadoFin.jff
# ══════════════════════════════════════════════════════════════════════════════
MAPA_TOKENS = {
    # Identificadores (letras minúsculas + dígitos opcionales)
    1:   'ID',

    # Operadores aritméticos (q2 → op; q3=%  q4=/  q5=*  q6=-  q7=+)
    3:   'OP_ART',   # %
    4:   'OP_ART',   # /
    5:   'OP_ART',   # *
    6:   'OP_ART',   # -
    7:   'OP_ART',   # +

    # Números enteros (q10) y decimales (q12)
    10:  'NUM',
    12:  'NUM',

    # Operadores de asignación simples: = (q13), != (q14→q17), :  (q15→q17)
    13:  'OP_ASG',   # =
    14:  'OP_LOG',   # !  (operador lógico NOT sin = siguiente)
    15:  'OP_RLC',   # <=
    16:  'OP_RLC',   # >=
    17:  'OP_RLC',   # == | >= | <= | !=

    # Operadores lógicos
    20:  'OP_LOG',   # |  (primer | )
    21:  'OP_LOG',   # ||
    126: 'OP_LOG',   # &&

    # Operadores de asignación compuesta: += (q30), -= (q33), *= (q29), /= (q31→q32)
    24:  'OP_ASG',   # = simple (q23→q24)
    29:  'OP_ASG',   # *= (q23→q26→q29)  o  /= (q23→q25→q29)
    30:  'OP_ASG',   # +=
    31:  'OP_ASG',   # += (ruta alterna)
    32:  'OP_ASG',   # /= (ruta alterna)
    33:  'OP_ASG',   # -=

    # Paréntesis
    49:  'PAR_CRR',  # )
    50:  'PAR_APR',  # (

    # Palabras reservadas (Mapeo corregido según automataAnidadoFin.jff)
    39:  'PR_FNS',        # FINSI
    48:  'PR_MIE',        # MIENTRAS / FINMIENTRAS
    55:  'PR_SI',         # SI (Estado 55)
    58:  'PR_SINO',       # SINO
    66:  'PR_DECIMAL',    # DECIMAL
    73:  'PR_LOGICO',     # LOGICO
    80:  'PR_CADENA',     # CADENA
    87:  'PR_ENTERO',     # ENTERO
    96:  'PR_PRS',        # IMPRIMIR
    101: 'PR_LEER',       # LEER
    107: 'PR_HACER',      # HACER
    116: 'PR_ENTONCES',   # ENTONCES
    123: 'PR_INICIO',     # INICIO
    127: 'PR_FIN',        # FIN
}

# Palabras reservadas completas para resolver ambigüedad con ID
# Si el lexema coincide exactamente, se reclasifica
PALABRAS_RESERVADAS = {
    'INICIO':          'PR_INICIO',
    'ENTERO':          'PR_ENTERO',
    'DECIMAL':         'PR_DECIMAL',
    'CADENA':          'PR_CADENA',
    'LOGICO':          'PR_LOGICO',
    'LEER':            'PR_LEER',
    'IMPRIMIR':        'PR_PRS',
    'SI':              'PR_SI',
    'ENTONCES':        'PR_ENTONCES',
    'SINO':            'PR_SINO',
    'FINSI':           'PR_FNS',
    'MIENTRAS':        'PR_MIE',
    'HACER':           'PR_HACER',
    'FINMIENTRAS':     'PR_MIE',
    'FIN':             'PR_FIN',
}


def tokenizar_con_dfa(codigo, estado_inicial_nfa, estados_finales, transiciones):
    """
    Aplica el algoritmo de tokenización con maximal munch usando el NFA cargado.
    También maneja casos especiales: cadenas de texto y caracteres desconocidos.

    Parámetros:
        codigo (str): Texto del código fuente a analizar.
        estado_inicial_nfa (int): Estado inicial del NFA.
        estados_finales (set): Conjunto de estados de aceptación del NFA.
        transiciones (dict): Tabla de transiciones {(estado, char) -> set(estado_siguiente)}.

    Retorna:
        list[tuple]: Lista de (tipo_token, lexema, numero_linea).
    """
    # Calcular estados iniciales efectivos calculando la clausura epsilon desde el estado inicial
    estados_arranque = calcular_clausura_epsilon({estado_inicial_nfa}, transiciones)
    
    tokens = []
    pos = 0
    linea = 1
    n = len(codigo)

    while pos < n:
        c = codigo[pos]

        # ── Salto de línea: solo contar ──────────────────────────────────────
        if c == '\n':
            linea += 1
            pos += 1
            continue

        # ── Espacio o tabulación: ignorar ────────────────────────────────────
        if c in (' ', '\t', '\r'):
            pos += 1
            continue

        # ── Cadenas de texto entre comillas dobles ───────────────────────────
        if c == '"':
            fin_cadena = codigo.find('"', pos + 1)
            if fin_cadena == -1:
                # Cadena no cerrada: tomar hasta el fin
                fin_cadena = n - 1
            lexema = codigo[pos:fin_cadena + 1]
            tokens.append(('CADENA', lexema, linea))
            pos = fin_cadena + 1
            continue

        # ── Tokenización con el NFA (maximal munch) ──────────────────────────
        estados_actuales = estados_arranque
        ultimo_estado_final = None
        ultimo_pos_final = pos
        i = pos

        # Acumular caracteres mientras existan transiciones válidas
        while i < n and estados_actuales:
            char = codigo[i]
            siguientes = set()
            for estado in estados_actuales:
                destinos = transiciones.get((estado, char))
                if destinos:
                    siguientes.update(destinos)
            
            # Aplicar clausura epsilon a los nuevos estados alcanzados
            estados_actuales = calcular_clausura_epsilon(siguientes, transiciones) if siguientes else set()
            i += 1

            # Registrar el último punto de aceptación (maximal munch)
            interseccion_finales = estados_actuales.intersection(estados_finales)
            if interseccion_finales:
                # Tomamos uno de los estados finales priorizando los definidos en MAPA_TOKENS
                for ef in interseccion_finales:
                    if ef in MAPA_TOKENS:
                        ultimo_estado_final = ef
                        break
                if ultimo_estado_final not in interseccion_finales:
                    ultimo_estado_final = list(interseccion_finales)[0]
                ultimo_pos_final = i

        # ── Emitir token si se encontró un estado final ───────────────────────
        if ultimo_estado_final is not None and ultimo_pos_final > pos:
            lexema = codigo[pos:ultimo_pos_final]
            tipo = MAPA_TOKENS.get(ultimo_estado_final, 'DESCONOCIDO')

            # Resolver ambigüedad: si el autómata dice ID, verificar palabras reservadas
            if tipo == 'ID' and lexema in PALABRAS_RESERVADAS:
                tipo = PALABRAS_RESERVADAS[lexema]

            # Reclasificar palabras reservadas reconocidas como otro tipo
            if lexema in PALABRAS_RESERVADAS:
                tipo = PALABRAS_RESERVADAS[lexema]

            tokens.append((tipo, lexema, linea))
            pos = ultimo_pos_final

        else:
            # ── Carácter no reconocido por el NFA ─────────────────────────────
            tokens.append(('DESCONOCIDO', c, linea))
            pos += 1

    return tokens


def analizar_archivo(ruta_archivo, estado_inicial, estados_finales, transiciones):
    """
    Lee un archivo de código fuente y lo tokeniza usando el DFA.

    Parámetros:
        ruta_archivo (str): Ruta al archivo de texto a analizar.
        estado_inicial, estados_finales, transiciones: Componentes del DFA.

    Retorna:
        list[tuple]: Lista de tokens (tipo, lexema, linea).
    """
    with open(ruta_archivo, 'r', encoding='utf-8') as f:
        codigo = f.read()
    return tokenizar_con_dfa(codigo, estado_inicial, estados_finales, transiciones)


def escribir_resultados(archivo_salida, resultados_por_archivo):
    """
    Escribe los resultados del análisis léxico en un archivo de texto formateado.

    Parámetros:
        archivo_salida (str): Ruta del archivo de salida.
        resultados_por_archivo (list[tuple]): Lista de (nombre_archivo, lista_tokens).
    """
    separador = '─' * 55

    with open(archivo_salida, 'w', encoding='utf-8') as f:
        for nombre_archivo, tokens in resultados_por_archivo:
            f.write(f"╔{'═' * 53}╗\n")
            f.write(f"║  Análisis de: {nombre_archivo:<38}║\n")
            f.write(f"╚{'═' * 53}╝\n")
            f.write(f"{'N° LÍNEA':<10} │ {'TOKEN':<20} │ {'LEXEMA'}\n")
            f.write(separador + '\n')

            for tipo, lexema, linea in tokens:
                f.write(f"{str(linea):<10} │ {tipo:<20} │ {lexema}\n")

            f.write('\n\n')


# ══════════════════════════════════════════════════════════════════════════════
# PUNTO DE ENTRADA PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    # ── Configuración de rutas ────────────────────────────────────────────────
    DIRECTORIO   = os.path.dirname(os.path.abspath(__file__))
    RUTA_JFF     = os.path.join(DIRECTORIO, 'automataAnidadoFin.jff')
    ARCHIVOS_PRUEBA = ['prueba1.txt', 'prueba2.txt', 'prueba3.txt']
    ARCHIVO_SALIDA  = os.path.join(DIRECTORIO, 'resultados_dfa.txt')

    # ── Cargar el DFA desde el archivo JFF ───────────────────────────────────
    print(f"[INFO] Cargando autómata desde: {RUTA_JFF}")
    estado_inicial, estados_finales, transiciones = cargar_automata_nfa(RUTA_JFF)

    print(f"[INFO] Estado inicial:   q{estado_inicial}")
    print(f"[INFO] Estados finales:  {sorted(estados_finales)}")
    print(f"[INFO] Transiciones cargadas: {len(transiciones)}")
    print()

    # ── Procesar cada archivo de prueba ──────────────────────────────────────
    resultados = []

    for nombre in ARCHIVOS_PRUEBA:
        ruta = os.path.join(DIRECTORIO, nombre)

        if not os.path.exists(ruta):
            print(f"[AVISO] El archivo '{nombre}' no existe. Saltando...")
            continue

        print(f"[INFO] Analizando: {nombre}")
        tokens = analizar_archivo(ruta, estado_inicial, estados_finales, transiciones)
        resultados.append((nombre, tokens))
        print(f"        → {len(tokens)} tokens encontrados.")

    # ── Escribir resultados ───────────────────────────────────────────────────
    if resultados:
        escribir_resultados(ARCHIVO_SALIDA, resultados)
        print(f"\n[OK] Resultados escritos en: {ARCHIVO_SALIDA}")
    else:
        print("[ERROR] No se procesó ningún archivo.")
