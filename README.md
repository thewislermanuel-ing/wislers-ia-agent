# 🤖 WISLER'S IA AGENT — Mini Agente de Inteligencia Artificial con Python y Gemini API

**WISLER'S IA AGENT** es un agente de consola local (CLI) para Windows desarrollado en Python que utiliza el SDK oficial **`google-genai`** de Google. Permite mantener conversaciones multi-turno con los modelos Gemini, ejecutar herramientas locales y web mediante *Function Calling*, rotar automáticamente de modelo ante saturación o límite de cuota, y exportar conversaciones directamente a archivos `.txt` o al Bloc de notas.

---

## ✨ Características Principales

- **SDK Oficial Moderno (`google-genai`)**: Utiliza `from google import genai` y `from google.genai import types` con sesiones de chat persistentes (`client.chats.create`).
- **Rotación Automática y Silenciosa (Auto-Fallback)**: Si el modelo activo falla por saturación (`503`), cuota agotada (`429`) o error transitorio de red, cambia automáticamente al siguiente modelo del pool sin interrumpir la conversación ni imprimir trazas largas.
- **Control Manual de Modelos (`/modelos`)**: Catálogo numerado interactivo. Los modelos de la serie `Gemini 4` y `decision` quedan protegidos para uso exclusivamente manual.
- **Herramientas Nativas (Function Calling)**:
  - `leer_local(ruta)`: Lee archivos de texto, código, CSV o JSON (hasta 10,000 caracteres) o lista directorios locales (hasta 80 elementos).
  - `guardar_local(ruta, contenido)`: Crea o sobrescribe archivos locales creando automáticamente sus carpetas padre.
  - `ver_web_o_buscar(url_o_consulta)`: Extrae el texto limpio de una URL (`http://` / `https://`) o realiza búsquedas en Internet cuando se ingresa una consulta.
- **Comandos Rápidos de Terminal**: Cambio de modelo, limpieza de memoria, exportación de historial con marca de tiempo y apertura automática en `notepad.exe`.
- **Compatibilidad Total con Windows**: Preparado para **CMD** y **PowerShell** con codificación UTF-8 (`chcp 65001` y `PYTHONUTF8=1`).

---

## 🛠️ Tecnologías, Librerías y Dependencias

| Tecnología / Librería | Versión mínima | Función en el proyecto |
| --- | --- | --- |
| **Python** | `3.9+` (recomendado `3.10+`) | Lenguaje base y entorno virtual `.venv`. |
| **`google-genai`** | `>=1.0.0` | SDK oficial de Google Gemini para chat, configuración y *Function Calling*. |
| **`python-dotenv`** | `>=1.0.0` | Carga automática de la variable `GEMINI_API_KEY` desde el archivo `.env`. |
| **`requests`** | `>=2.31.0` | Peticiones HTTP para descarga de páginas web y consultas de búsqueda. |
| **`beautifulsoup4`** | `>=4.12.0` | Limpieza y extracción de texto legible desde contenido HTML. |
| **Librería estándar de Python** | Integrada | `os`, `sys`, `re`, `pathlib`, `subprocess`, `datetime`, `urllib.parse`, `ctypes`. |

---

## 📂 Estructura de Carpetas y Archivos

```text
wislers-ia-agent/
├── agente_basico.py      # Código fuente principal del agente CLI, herramientas y fallback
├── iniciar_basico.bat    # Script de inicio rápido en Windows (UTF-8 + activación de .venv)
├── requirements.txt      # Lista de dependencias del proyecto para pip
├── .env.example          # Plantilla de ejemplo para configurar GEMINI_API_KEY
├── .gitignore            # Excluye .env, .venv/, __pycache__/ y historial_chats/ del repositorio
├── README.md             # Documentación completa del proyecto
│
├── .env                  # (Local, no incluido en Git) Tu clave real de Gemini API
├── .venv/                # (Local, no incluido en Git) Entorno virtual de Python
└── historial_chats/      # (Local, generado al exportar) Chats guardados en formato .txt
```

### Descripción de los archivos principales

- **`agente_basico.py`**: Implementa la inicialización del cliente `genai.Client`, la gestión de credenciales (`GEMINI_API_KEY`), el catálogo y pool de modelos, las 3 herramientas nativas registradas en `types.GenerateContentConfig(tools=[...])`, la rotación automática ante fallos transitorios preservando el historial (`chat.get_history(curated=True)`) y el bucle interactivo de comandos.
- **`iniciar_basico.bat`**: Configura la consola de Windows en UTF-8 (`chcp 65001`), activa automáticamente `.venv\Scripts\activate.bat` si existe y ejecuta `agente_basico.py` (con respaldo automático a `py -3` o `python`).
- **`requirements.txt`**: Define los paquetes exactos que instala `pip`.
- **`.env.example`**: Sirve como guía segura para crear el archivo `.env` sin exponer claves reales en el repositorio.

---

## 🔑 Cómo Obtener tu Gemini API Key

1. Ingresa a **[Google AI Studio](https://aistudio.google.com/)** e inicia sesión con tu cuenta de Google.
2. En el menú lateral o panel principal, haz clic en **"Get API key"** (*Obtener clave de API*).
3. Selecciona **"Create API key"** (*Crear clave de API*) y asóciala a un proyecto nuevo o existente de Google Cloud.
4. Copia la clave generada y guárdala en un lugar seguro.

> **Importante:** Nunca subas tu archivo `.env` ni compartas tu API Key en repositorios públicos. El archivo `.gitignore` de este proyecto ya bloquea `.env` automáticamente.

---

## 🚀 Instalación, Configuración y Ejecución (Paso a Paso)

### 1. Clonar el repositorio

```powershell
git clone https://github.com/thewislermanuel-ing/wislers-ia-agent.git
cd wislers-ia-agent
```

### 2. Crear y activar el entorno virtual (`.venv`)

**En PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> Si en Windows el comando `python` abre la tienda de Microsoft, usa `py -3 -m venv .venv` en su lugar.  
> Si PowerShell bloquea la activación de scripts, ejecuta primero: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.

**En CMD (Símbolo del sistema):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

### 3. Instalar las dependencias

Con el entorno virtual activado:

```powershell
pip install -r requirements.txt
```

### 4. Configurar la `GEMINI_API_KEY`

Crea un archivo `.env` en la raíz del proyecto a partir de `.env.example`:

**PowerShell / CMD:**

```bat
copy .env.example .env
```

Abre el archivo `.env` y reemplaza el valor con tu clave real:

```env
GEMINI_API_KEY=tu_clave_real_de_google_ai_studio
```

*(Opcional)* Si no creas el archivo `.env`, al iniciar el agente te pedirá la clave directamente por consola (`input()`).

### 5. Ejecutar el Mini Agente

**Opción A — Inicio rápido en Windows (doble clic o terminal):**

```bat
iniciar_basico.bat
```

**Opción B — Ejecución directa con Python (con `.venv` activo):**

```powershell
python agente_basico.py
```

---

## 💬 Comandos Especiales de Consola

Dentro de la sesión de **WISLER'S IA AGENT**, puedes usar los siguientes comandos:

| Comando | Alias aceptados | Acción |
| --- | --- | --- |
| `/modelos` | `modelos` | Muestra el catálogo numerado para cambiar el modelo activo. Presionar `Enter` mantiene el actual. |
| `/limpiar` | `limpiar`, `cls`, `clear` | Limpia la pantalla de la terminal y reinicia el historial de memoria del chat. |
| `/guardar` | `guardar` | Exporta la conversación completa a `historial_chats/chat_YYYYMMDD_HHMMSS.txt`. |
| `/notepad` | `notepad`, `bloc` | Exporta la conversación a `.txt` y la abre automáticamente en el Bloc de notas (`notepad.exe`). |
| `/salir` | `salir`, `exit`, `quit` | Cierra la sesión del agente. |

---

## 🧠 Gestión de Modelos y Rotación Automática

- **Modelo inicial por defecto:** `gemini-3.5-flash`
- **Pool de rotación automática:** `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-2.5-flash`
- **Catálogo completo (`/modelos`):**
  1. `gemini-3.5-flash`
  2. `gemini-3.8-flash`
  3. `gemini-3.5-flash-lite`
  4. `gemini-3.1-flash-lite`
  5. `gemini-2.5-flash`
  6. `gemini-4-hydrogen` *(solo manual)*
  7. `gemini-4-neon` *(solo manual)*
  8. `gemini-4-carbon` *(solo manual)*
  9. `gemini-4-argon` *(solo manual)*
  10. `gemini-decision-1` *(solo manual)*

Si seleccionas mediante `/modelos` un modelo que está fuera del pool automático, este se coloca al inicio del pool activo manteniendo el historial de la conversación.

---

## 🧪 Ejemplos de Uso con Herramientas

Una vez iniciado el agente, puedes probar prompts como:

- **Explorar archivos locales (`leer_local`):**
  > *"Lista los archivos del directorio actual y dime qué dependencias usa `requirements.txt`."*
- **Crear archivos locales (`guardar_local`):**
  > *"Crea un archivo `notas/resumen.txt` con una lista de 5 buenas prácticas de Python."*
- **Consultar la web (`ver_web_o_buscar`):**
  > *"Busca qué novedades trae Python 3.13 y resúmelas en 4 puntos."*
  > *"Lee el contenido de https://example.com y resúmelo."*
