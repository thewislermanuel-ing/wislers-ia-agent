import os
import re
import subprocess
import sys
import warnings
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qs, unquote, urlparse

warnings.filterwarnings("ignore", category=FutureWarning, module=r"google\..*")

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

# Configuración de consola UTF-8 en Windows (CMD y PowerShell)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
if os.name == "nt":
    os.system("")  # Habilita secuencias ANSI en terminales Windows modernas

# Identidad y constantes de modelos
NOMBRE_AGENTE = "WISLER'S IA AGENT"
MODELO_POR_DEFECTO = "gemini-3.5-flash"
AUTO_POOL_BASE = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
]
CATALOGO_MODELOS = [
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-4-argon",
    "gemini-decision-1",
]

# Límites y rutas
LIMITE_CARACTERES_LECTURA = 10_000
LIMITE_ELEMENTOS_DIRECTORIO = 80
CARPETA_HISTORIAL = Path("historial_chats")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

INSTRUCCIONES_SISTEMA = (
    f"Eres {NOMBRE_AGENTE}, un asistente técnico de consola en Windows, preciso y directo. "
    "Responde en español salvo que el usuario pida otro idioma. "
    "Tienes acceso a herramientas locales (leer_local, guardar_local) y "
    "de red (ver_web_o_buscar); úsalas cuando el usuario solicite consultar "
    "archivos, directorios, guardar código/notas o buscar información en línea."
)


# ============================================================================
# HERRAMIENTAS NATIVAS (Function Calling)
# ============================================================================

def leer_local(ruta: str) -> str:
    """Lee un archivo de texto (código, CSV, JSON, TXT, etc.) o lista un directorio local.

    Args:
        ruta: Ruta absoluta o relativa al archivo o directorio a inspeccionar.

    Returns:
        Contenido del archivo (máximo 10,000 caracteres) o listado del directorio
        (máximo 80 elementos), o un mensaje descriptivo si ocurre un error.
    """
    try:
        ruta_expandida = os.path.expandvars(os.path.expanduser(ruta.strip()))
        objetivo = Path(ruta_expandida).resolve()

        if not objetivo.exists():
            return f"Error: La ruta '{ruta}' no existe ({objetivo})."

        if objetivo.is_dir():
            entradas = sorted(
                objetivo.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower()),
            )
            total = len(entradas)
            visibles = entradas[:LIMITE_ELEMENTOS_DIRECTORIO]
            lineas = [f"Directorio: {objetivo} (elementos visibles: {len(visibles)} de {total})"]

            for item in visibles:
                if item.is_dir():
                    lineas.append(f"[DIR]  {item.name}/")
                else:
                    try:
                        tamano = item.stat().st_size
                        lineas.append(f"[FILE] {item.name} ({tamano} bytes)")
                    except OSError:
                        lineas.append(f"[FILE] {item.name}")

            if total > LIMITE_ELEMENTOS_DIRECTORIO:
                restantes = total - LIMITE_ELEMENTOS_DIRECTORIO
                lineas.append(f"... y {restantes} elementos adicionales omitidos.")

            return "\n".join(lineas)

        if objetivo.is_file():
            contenido = None
            for codificacion in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
                try:
                    contenido = objetivo.read_text(encoding=codificacion)
                    break
                except UnicodeDecodeError:
                    continue

            if contenido is None:
                contenido = objetivo.read_bytes().decode("utf-8", errors="replace")

            if len(contenido) > LIMITE_CARACTERES_LECTURA:
                recortado = contenido[:LIMITE_CARACTERES_LECTURA]
                return (
                    f"{recortado}\n\n"
                    f"[Contenido truncado a {LIMITE_CARACTERES_LECTURA} caracteres "
                    f"de un total de {len(contenido)}.]"
                )
            return contenido

        return f"Error: '{objetivo}' no es un archivo regular ni un directorio."

    except PermissionError:
        return f"Error de permisos al intentar leer '{ruta}'."
    except OSError as exc:
        return f"Error del sistema al leer '{ruta}': {exc}"


def guardar_local(ruta: str, contenido: str) -> str:
    """Crea o sobrescribe un archivo local con el contenido indicado.

    Crea automáticamente las carpetas padre si no existen.

    Args:
        ruta: Ruta del archivo a crear o sobrescribir.
        contenido: Texto completo a escribir en el archivo (UTF-8).

    Returns:
        Confirmación con la ruta absoluta y el tamaño guardado, o mensaje de error.
    """
    try:
        ruta_expandida = os.path.expandvars(os.path.expanduser(ruta.strip()))
        destino = Path(ruta_expandida).resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido, encoding="utf-8")
        return (
            f"Archivo guardado correctamente en '{destino}' "
            f"({len(contenido)} caracteres)."
        )
    except PermissionError:
        return f"Error de permisos al intentar escribir en '{ruta}'."
    except OSError as exc:
        return f"Error del sistema al guardar '{ruta}': {exc}"


def _limpiar_texto_html(html: str) -> str:
    """Extrae texto legible desde HTML eliminando scripts, estilos y ruido."""
    soup = BeautifulSoup(html, "html.parser")
    for etiqueta in soup(["script", "style", "noscript", "svg"]):
        etiqueta.decompose()

    texto = soup.get_text(separator="\n")
    lineas = [re.sub(r"\s+", " ", linea).strip() for linea in texto.splitlines()]
    lineas_limpias = [linea for linea in lineas if linea]
    resultado = "\n".join(lineas_limpias)

    if len(resultado) > LIMITE_CARACTERES_LECTURA:
        return (
            f"{resultado[:LIMITE_CARACTERES_LECTURA]}\n\n"
            f"[Contenido web truncado a {LIMITE_CARACTERES_LECTURA} caracteres.]"
        )
    return resultado


def _limpiar_url_ddg(href: str) -> str:
    """Resuelve enlaces de redirección de DuckDuckGo a su URL destino real."""
    if not href:
        return ""
    if href.startswith("//"):
        href = f"https:{href}"
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        if "uddg" in qs and qs["uddg"]:
            return unquote(qs["uddg"][0])
    return href


def ver_web_o_buscar(url_o_consulta: str) -> str:
    """Visita una URL web y extrae su contenido o realiza una búsqueda en Internet.

    Args:
        url_o_consulta: Una URL completa (http:// o https://) para leer su contenido,
            o una consulta de texto para buscar resultados en la web.

    Returns:
        Texto extraído de la página web (hasta 10,000 caracteres) o lista de
        resultados de búsqueda con título, enlace y resumen.
    """
    entrada = url_o_consulta.strip()
    if not entrada:
        return "Error: Debes proporcionar una URL o una consulta de búsqueda."

    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    }

    # Caso 1: Lectura directa de URL
    if entrada.lower().startswith(("http://", "https://")):
        try:
            resp = requests.get(entrada, headers=headers, timeout=15)
            resp.raise_for_status()
            tipo = resp.headers.get("Content-Type", "").lower()

            if "html" in tipo or "<html" in resp.text[:500].lower():
                texto = _limpiar_texto_html(resp.text)
                return f"URL: {resp.url}\n\n{texto}" if texto else f"URL {resp.url} sin texto legible."

            cuerpo = resp.text[:LIMITE_CARACTERES_LECTURA]
            if len(resp.text) > LIMITE_CARACTERES_LECTURA:
                cuerpo += f"\n\n[Contenido truncado a {LIMITE_CARACTERES_LECTURA} caracteres.]"
            return f"URL: {resp.url}\n\n{cuerpo}"

        except requests.RequestException as exc:
            return f"Error al acceder a la URL '{entrada}': {exc}"

    # Caso 2: Búsqueda web por consulta
    resultados: List[str] = []
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": entrada},
            headers=headers,
            timeout=15,
        )
        if resp.ok:
            soup = BeautifulSoup(resp.text, "html.parser")
            bloques = soup.select("div.result")
            for idx, bloque in enumerate(bloques[:8], start=1):
                enlace = bloque.select_one("a.result__a")
                resumen_el = bloque.select_one(".result__snippet")
                if not enlace:
                    continue
                titulo = enlace.get_text(strip=True)
                url_real = _limpiar_url_ddg(enlace.get("href", ""))
                resumen = resumen_el.get_text(" ", strip=True) if resumen_el else ""
                resultados.append(f"{idx}. {titulo}\n   URL: {url_real}\n   {resumen}")
    except requests.RequestException:
        pass

    if resultados:
        return f"Resultados de búsqueda para '{entrada}':\n\n" + "\n\n".join(resultados)

    # Respaldo: API instantánea de DuckDuckGo y Wikipedia
    try:
        ddg_api = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": entrada, "format": "json", "no_html": 1, "skip_disambig": 1},
            headers=headers,
            timeout=10,
        )
        if ddg_api.ok:
            data = ddg_api.json()
            resumen = data.get("AbstractText")
            fuente = data.get("AbstractURL")
            if resumen:
                return f"Resumen ({fuente}):\n{resumen}"
    except (requests.RequestException, ValueError):
        pass

    try:
        wiki = requests.get(
            "https://es.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": entrada,
                "format": "json",
                "utf8": 1,
                "srlimit": 5,
            },
            headers=headers,
            timeout=10,
        )
        if wiki.ok:
            hits = wiki.json().get("query", {}).get("search", [])
            if hits:
                lineas = [f"Resultados relacionados en Wikipedia para '{entrada}':"]
                for i, h in enumerate(hits, start=1):
                    snippet = BeautifulSoup(h.get("snippet", ""), "html.parser").get_text()
                    titulo = h.get("title", "")
                    lineas.append(f"{i}. {titulo}: {snippet}")
                return "\n".join(lineas)
    except (requests.RequestException, ValueError):
        pass

    return f"No se obtuvieron resultados web para '{entrada}'."


# ============================================================================
# GESTIÓN DE MODELOS, HISTORIAL Y FALLBACK
# ============================================================================

def es_modelo_solo_manual(modelo: str) -> bool:
    """Devuelve True si el modelo pertenece a la serie Gemini 4 o decision."""
    nombre = modelo.lower()
    return nombre.startswith("gemini-4") or "decision" in nombre


def construir_pool_activo(modelo_inicial: str) -> List[str]:
    """Construye el pool activo asegurando que Gemini 4/decision no entren por rotación."""
    pool = [modelo_inicial]
    for candidato in [MODELO_POR_DEFECTO, *AUTO_POOL_BASE]:
        if candidato not in pool and not es_modelo_solo_manual(candidato):
            pool.append(candidato)
    return pool


def es_error_transitorio_o_cuota(exc: Exception) -> bool:
    """Determina si un error amerita rotar silenciosamente al siguiente modelo."""
    if isinstance(exc, errors.APIError):
        codigo = getattr(exc, "code", None)
        mensaje = (getattr(exc, "message", "") or str(exc)).lower()

        if codigo in (401, 403) and any(
            p in mensaje for p in ("api key", "api_key_invalid", "invalid argument")
        ):
            return False

        if codigo in (404, 408, 429, 500, 502, 503, 504):
            return True

        palabras_transitorias = (
            "503",
            "429",
            "overloaded",
            "unavailable",
            "quota",
            "resource_exhausted",
            "rate limit",
            "too many requests",
            "deadline",
            "timeout",
            "try again",
            "not found",
        )
        return any(p in mensaje for p in palabras_transitorias)

    if isinstance(exc, (TimeoutError, ConnectionError, OSError)):
        return True

    texto = str(exc).lower()
    return any(
        p in texto
        for p in ("503", "429", "overloaded", "unavailable", "quota", "timeout", "connection")
    )


def crear_configuracion() -> types.GenerateContentConfig:
    """Genera la configuración compartida de Gemini con herramientas nativas."""
    return types.GenerateContentConfig(
        system_instruction=INSTRUCCIONES_SISTEMA,
        tools=[leer_local, guardar_local, ver_web_o_buscar],
        temperature=0.4,
    )


def crear_chat(
    client: genai.Client,
    modelo: str,
    config: types.GenerateContentConfig,
    historial: Optional[List[types.Content]] = None,
):
    """Inicializa una sesión de chat preservando el historial si existe."""
    return client.chats.create(
        model=modelo,
        config=config,
        history=historial or [],
    )


def obtener_api_key() -> str:
    """Lee GEMINI_API_KEY de entorno/.env o la solicita por terminal."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'")
    if api_key:
        return api_key

    print("No se encontró la variable GEMINI_API_KEY en el entorno ni en .env.")
    while True:
        ingresada = input("Ingresa tu GEMINI_API_KEY: ").strip().strip('"').strip("'")
        if ingresada:
            os.environ["GEMINI_API_KEY"] = ingresada
            return ingresada
        print("La clave no puede estar vacía. Inténtalo nuevamente.")


def limpiar_pantalla() -> None:
    """Limpia la consola de forma compatible con Windows y sistemas POSIX."""
    os.system("cls" if os.name == "nt" else "clear")


def formatear_historial_texto(chat, modelo_actual: str) -> str:
    """Convierte el historial del chat en texto plano legible para exportación."""
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    encabezado = [
        "============================================================",
        f"HISTORIAL DE CONVERSACIÓN - {NOMBRE_AGENTE}",
        f"Fecha de exportación: {ahora}",
        f"Modelo activo: {modelo_actual}",
        "============================================================",
        "",
    ]

    bloques: List[str] = []
    historial = chat.get_history(curated=True)
    for contenido in historial:
        rol = "USUARIO" if contenido.role == "user" else NOMBRE_AGENTE
        partes_texto: List[str] = []

        for parte in contenido.parts or []:
            if getattr(parte, "text", None):
                partes_texto.append(parte.text.strip())
            elif getattr(parte, "function_call", None):
                fc = parte.function_call
                partes_texto.append(f"[Llamada a herramienta: {fc.name}]")
            elif getattr(parte, "function_response", None):
                fr = parte.function_response
                partes_texto.append(f"[Resultado de herramienta: {fr.name}]")

        texto_unido = "\n".join(p for p in partes_texto if p)
        if texto_unido:
            bloques.append(f"[{rol}]\n{texto_unido}\n")

    if not bloques:
        bloques.append("(Sin mensajes registrados en esta sesión.)\n")

    return "\n".join(encabezado + bloques)


def exportar_conversacion(chat, modelo_actual: str) -> Path:
    """Guarda la conversación actual en historial_chats/ con marca de tiempo."""
    CARPETA_HISTORIAL.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    archivo = CARPETA_HISTORIAL / f"chat_{marca}.txt"
    contenido = formatear_historial_texto(chat, modelo_actual)
    archivo.write_text(contenido, encoding="utf-8")
    return archivo.resolve()


def abrir_en_notepad(ruta_archivo: Path) -> None:
    """Abre el archivo exportado en el Bloc de notas de Windows."""
    try:
        subprocess.Popen(["notepad.exe", str(ruta_archivo)])
    except OSError as exc:
        print(f"No se pudo abrir Notepad automáticamente: {exc}")


def menu_modelos(modelo_actual: str) -> Optional[str]:
    """Muestra el catálogo numerado de modelos y devuelve el elegido (o None si se mantiene)."""
    print("\n--- CATÁLOGO DE MODELOS ---")
    for idx, nombre in enumerate(CATALOGO_MODELOS, start=1):
        etiquetas = []
        if nombre == modelo_actual:
            etiquetas.append("actual")
        if es_modelo_solo_manual(nombre):
            etiquetas.append("solo manual")
        sufijo = f" ({', '.join(etiquetas)})" if etiquetas else ""
        print(f"  {idx:>2}. {nombre}{sufijo}")
    print("---------------------------")

    seleccion = input("Elige un número (Enter para mantener el actual): ").strip()
    if not seleccion:
        print(f"Se mantiene el modelo actual: {modelo_actual}\n")
        return None

    if not seleccion.isdigit():
        print("Entrada no válida. Se mantiene el modelo actual.\n")
        return None

    indice = int(seleccion)
    if not (1 <= indice <= len(CATALOGO_MODELOS)):
        print("Número fuera de rango. Se mantiene el modelo actual.\n")
        return None

    elegido = CATALOGO_MODELOS[indice - 1]
    print(f"Modelo seleccionado: {elegido}\n")
    return elegido


def extraer_texto_respuesta(respuesta) -> str:
    """Extrae texto de la respuesta sin disparar advertencias por thought_signature."""
    candidatos = getattr(respuesta, "candidates", None) or []
    if candidatos:
        contenido = getattr(candidatos[0], "content", None)
        partes = getattr(contenido, "parts", None) or []
        textos = [
            parte.text
            for parte in partes
            if getattr(parte, "text", None) and not getattr(parte, "thought", False)
        ]
        if textos:
            return "".join(textos).strip()
    texto = getattr(respuesta, "text", None)
    return texto.strip() if texto else ""


def enviar_mensaje_con_fallback(
    client: genai.Client,
    config: types.GenerateContentConfig,
    chat,
    pool_activo: List[str],
    mensaje: str,
):
    """Envía un mensaje al modelo activo y rota silenciosamente ante errores transitorios."""
    historial_respaldo = list(chat.get_history(curated=True))
    ultimo_error: Optional[Exception] = None

    for idx, modelo_candidato in enumerate(pool_activo):
        chat_trabajo = (
            chat
            if idx == 0
            else crear_chat(client, modelo_candidato, config, historial_respaldo)
        )
        try:
            respuesta = chat_trabajo.send_message(mensaje)
            texto = extraer_texto_respuesta(respuesta)
            if not texto:
                texto = "(El modelo completó la operación sin texto adicional.)"
            nuevo_pool = construir_pool_activo(modelo_candidato)
            return texto, chat_trabajo, modelo_candidato, nuevo_pool

        except Exception as exc:
            ultimo_error = exc
            if not es_error_transitorio_o_cuota(exc):
                raise

    raise RuntimeError(
        f"Todos los modelos del pool activo fallaron temporalmente ({ultimo_error})."
    )


# ============================================================================
# BUCLE PRINCIPAL CLI
# ============================================================================

def mostrar_banner(modelo_actual: str) -> None:
    """Imprime la cabecera de bienvenida y comandos disponibles."""
    print("============================================================")
    print(f" {NOMBRE_AGENTE} (Google GenAI CLI - Windows)")
    print(f" Modelo inicial : {modelo_actual}")
    print(" Comandos       : /modelos | /limpiar | /guardar | /notepad | /salir")
    print("============================================================\n")


def main() -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(NOMBRE_AGENTE)
        except Exception:
            pass

    api_key = obtener_api_key()
    client = genai.Client(api_key=api_key)
    config = crear_configuracion()

    modelo_actual = MODELO_POR_DEFECTO
    pool_activo = construir_pool_activo(modelo_actual)
    chat = crear_chat(client, modelo_actual, config)

    mostrar_banner(modelo_actual)

    while True:
        try:
            entrada = input(f"[{modelo_actual}] Tú > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nSesión finalizada.")
            break

        if not entrada:
            continue

        comando = entrada.lower()

        if comando in ("/salir", "salir", "exit", "quit"):
            print("Hasta luego.")
            break

        if comando in ("/limpiar", "limpiar", "cls", "clear"):
            limpiar_pantalla()
            chat = crear_chat(client, modelo_actual, config)
            mostrar_banner(modelo_actual)
            print("Historial de memoria reiniciado.\n")
            continue

        if comando in ("/modelos", "modelos"):
            elegido = menu_modelos(modelo_actual)
            if elegido and elegido != modelo_actual:
                historial_actual = list(chat.get_history(curated=True))
                modelo_actual = elegido
                pool_activo = construir_pool_activo(modelo_actual)
                chat = crear_chat(client, modelo_actual, config, historial_actual)
            continue

        if comando in ("/guardar", "guardar"):
            ruta = exportar_conversacion(chat, modelo_actual)
            print(f"Conversación exportada en: {ruta}\n")
            continue

        if comando in ("/notepad", "notepad", "bloc"):
            ruta = exportar_conversacion(chat, modelo_actual)
            print(f"Conversación exportada en: {ruta}")
            abrir_en_notepad(ruta)
            print("Abriendo en Bloc de notas...\n")
            continue

        try:
            respuesta_texto, chat, modelo_actual, pool_activo = enviar_mensaje_con_fallback(
                client=client,
                config=config,
                chat=chat,
                pool_activo=pool_activo,
                mensaje=entrada,
            )
            print(f"\n[{modelo_actual}] {NOMBRE_AGENTE} >\n{respuesta_texto}\n")

        except errors.APIError as exc:
            codigo = getattr(exc, "code", "N/A")
            mensaje_err = getattr(exc, "message", str(exc))
            print(f"\nError de API ({codigo}): {mensaje_err}\n")
        except RuntimeError as exc:
            print(f"\nAviso: {exc}\n")
        except Exception as exc:
            print(f"\nNo se pudo completar la solicitud: {exc}\n")


if __name__ == "__main__":
    main()
