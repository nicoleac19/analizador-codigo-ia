# Analizador de calidad de código: PHP, Java y Python

Plataforma web de laboratorio (Ingeniería de Software) con dos componentes integrados:
1. **Investigación**: artículo académico completo (`investigacion.html`).
2. **Analizador de código** (`index.html` + `backend/`): indica indicios de asistencia de IA, errores y malas prácticas.
Solo hace análisis estático: **nunca ejecuta el código analizado**.

## Estructura
```
index.html, investigacion.html, config.js   Frontend (GitHub Pages)
backend/   API Flask, analizadores, catálogo de reglas (analyzer/rules.yaml), pruebas, Dockerfile
corpus/    Casos de prueba con defectos sembrados y archivos externos con atribución (ATRIBUCIONES.md)
docs/      CASOS_DE_PRUEBA.md
render.yaml  Configuración del backend en Render
```

## Despliegue (todo gratuito)
La página y el backend se publican por separado. **Docker solo empaqueta el backend**; no aloja la página.

### 1. Subir el proyecto a GitHub
Repositorio: `https://github.com/nicoleac19/analizador-codigo-ia` (público).
Descomprime el .zip y sube **el contenido** (no la carpeta contenedora). Con Git:
```
git clone https://github.com/nicoleac19/analizador-codigo-ia.git
# copia aquí todo el contenido del .zip
cd analizador-codigo-ia
git add . && git commit -m "Proyecto completo" && git push
```
Sin Git: en GitHub, *Add file → Upload files* y arrastra las carpetas. Si el navegador limita la cantidad de archivos por subida, hazlo en varias tandas.

### 2. Backend en Render
1. Crea una cuenta en render.com (puedes entrar con GitHub).
2. *New → Blueprint*, elige el repositorio `analizador-codigo-ia` y confirma. Render lee `render.yaml` y construye el contenedor (la primera vez tarda varios minutos).
3. Cuando termine, copia la URL del servicio (algo como `https://analizador-codigo-ia-api.onrender.com`).
4. Comprueba abriendo `<URL>/api/ping` (debe responder `{"ok":true}`) y `<URL>/api/health` (versiones de las herramientas).

### 3. Conectar la página con el backend
Edita `config.js` y pon la URL de Render:
```
window.API_BASE = "https://analizador-codigo-ia-api.onrender.com";
```
Guarda y sube el cambio.

### 4. Publicar la página en GitHub Pages
En el repositorio: *Settings → Pages → Build and deployment → Deploy from a branch → `main` / `(root)` → Save*.
La página queda en `https://nicoleac19.github.io/analizador-codigo-ia/` (puede tardar un par de minutos). Ese es el enlace para el evaluador.

### 5. Antes de la evaluación
- El plan gratuito de Render **se duerme tras 15 minutos sin uso**. Abre la página 2 minutos antes: mostrará «Iniciando servidor…» y habilitará el botón cuando responda.
- Si cambias el nombre de usuario o del repositorio, ajusta `ALLOWED_ORIGINS` en `render.yaml` (solo el origen, p. ej. `https://usuario.github.io`).

## Ejecución local
Requisitos: Python 3.12, PHP 8.3 (con `php-xml`, `php-mbstring`), JDK 21, y las herramientas en una carpeta (`TOOLS_DIR`) con: `phpstan.phar`, `phpcs.phar`, `checkstyle.jar`, `pmd-bin-7.30.0/`, `spotbugs-4.10.5/` (URLs con versión fija en `backend/Dockerfile`).
```
cd backend
pip install -r requirements.txt
export TOOLS_DIR=/ruta/a/herramientas
python app.py          # http://localhost:8000
```
Abre `index.html` en el navegador (con `config.js` apuntando a localhost). Pruebas: `python -m pytest tests/test_api.py -q`.

## Seguridad y límites
Extensiones permitidas `.py/.php/.java`, UTF-8, máximo 200 KB por archivo y 6 archivos; un análisis a la vez; límite de peticiones; CORS restringido a la página; ningún código se guarda (directorio temporal que se elimina).

## Notas
- El `Dockerfile` no pudo construirse en el entorno donde se desarrolló (sin Docker); sus pasos y las versiones fijadas se verificaron por separado y el backend se probó con `gunicorn` como usuario sin privilegios. Si el despliegue falla, revisa el registro de construcción en Render.
