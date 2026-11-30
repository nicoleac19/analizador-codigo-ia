# Casos de prueba (QA)

Ejecutados con `pytest` sobre la API real (`backend/tests/test_api.py`); las herramientas de análisis se ejecutan de verdad.
Última ejecución: **40 de 40 pruebas pasan** (unos 55 s; CP-050 agrupa 3 variantes: Python, PHP y Java). Además, el límite de peticiones (HTTP 429) se verificó manualmente con `RATE_LIMIT="5 per minute"`: la sexta petición devuelve 429 y `/api/ping` está exento.

## Cómo ejecutarlas
```
cd backend
export TOOLS_DIR=/ruta/a/las/herramientas   # ver README
python -m pytest tests/test_api.py -q
```

## Casos automatizados
| ID | Prueba | Resultado esperado | Último resultado |
|---|---|---|---|
| CP-001 | Ping de disponibilidad | 200 y {ok:true} | Pasa |
| CP-002 | Estado y versiones de herramientas | 200; lista versiones de ruff, pylint, phpstan, pmd, spotbugs | Pasa |
| CP-003 | Catálogo de reglas | 200; al menos 40 reglas | Pasa |
| CP-004 | Ruta inexistente | 404 con JSON y código NO_ENCONTRADO | Pasa |
| CP-005 | GET sobre /api/analyze | 405 METODO_NO_PERMITIDO | Pasa |
| CP-006 | CORS con origen de GitHub Pages | Cabecera Access-Control-Allow-Origin presente | Pasa |
| CP-010 | Lenguaje no soportado (ruby) | 400 LENGUAJE_NO_SOPORTADO | Pasa |
| CP-011 | Sin lenguaje | 400 LENGUAJE_NO_SOPORTADO | Pasa |
| CP-012 | Sin campo de código | 400 SIN_CODIGO | Pasa |
| CP-013 | Código solo con espacios | 400 ARCHIVO_VACIO | Pasa |
| CP-014 | JSON mal formado | 400 | Pasa |
| CP-015 | Archivo .php con lenguaje python | 400 EXTENSION_NO_COINCIDE | Pasa |
| CP-016 | Nombre de archivo con caracteres peligrosos | 400 NOMBRE_INVALIDO | Pasa |
| CP-017 | Nombre con ../ (path traversal) | 200; se neutraliza a passwd.py | Pasa |
| CP-018 | Archivo binario (bytes nulos) | 400 ARCHIVO_BINARIO | Pasa |
| CP-019 | Archivo no UTF-8 | 400 CODIFICACION_INVALIDA | Pasa |
| CP-020 | Archivo mayor de 200 KB | 413 ARCHIVO_MUY_GRANDE | Pasa |
| CP-021 | Petición mayor de 1 MB | 413 | Pasa |
| CP-022 | Siete archivos (máximo 6) | 400 DEMASIADOS_ARCHIVOS | Pasa |
| CP-023 | Dos archivos con el mismo nombre | 400 NOMBRE_DUPLICADO | Pasa |
| CP-024 | Módulo inexistente | 400 MODULO_INVALIDO | Pasa |
| CP-030 | Python con variable no definida | Error undefined-name; respuesta con los 3 módulos | Pasa |
| CP-031 | Python con error de sintaxis | Solo el error de sintaxis; aviso de análisis detenido | Pasa |
| CP-032 | Archivo .php sin código PHP | 0 hallazgos y aviso «no contiene código PHP» | Pasa |
| CP-033 | PHP con error de sintaxis | Error de sintaxis y nota sobre la versión de PHP | Pasa |
| CP-034 | Java pegado: nombre del archivo | Toma el nombre de la clase pública; ejecuta javac | Pasa |
| CP-035 | Java con clase faltante (Main sin Student) | Cuenta como contexto no disponible, no como error | Pasa |
| CP-036 | Java de 3 archivos compilados juntos | 0 contexto y sin errores de compilación | Pasa |
| CP-037 | Selección de módulos (solo errores) | Módulos 1 y 3 en null | Pasa |
| CP-038 | Archivo de 1 línea | IA «insuficiente» (menos de 12 líneas de código) | Pasa |
| CP-039 | Separación de módulos | Ningún tipo de hallazgo aparece en Errores y en Malas prácticas a la vez | Pasa |
| CP-040 | Módulo 1: limitaciones y evidencia | Incluye limitaciones, nivel válido y evidencia por rasgo | Pasa |
| CP-050 | Código malicioso (Python, PHP, Java) no se ejecuta | No se crean archivos de prueba en /tmp (3 variantes) | Pasa |
| CP-051 | Limpieza de directorios temporales | No quedan carpetas lab_* tras analizar | Pasa |
| CP-060 | Servidor ocupado | 503 SERVIDOR_OCUPADO con cabecera Retry-After | Pasa |
| CP-061 | Herramienta caída (Ruff) | 200 con aviso; Pylint sigue funcionando | Pasa |
| CP-062 | Timeout de herramienta (Bandit) | 200 con aviso | Pasa |
| CP-063 | Error interno inesperado | 500 ERROR_INTERNO sin filtrar detalles internos | Pasa |

## Casos manuales sugeridos (verificación funcional de los 3 módulos)
Cada archivo de `corpus/` tiene defectos sembrados con su línea documentada en `corpus/manifest_resuelto.json`.
Pega o sube el archivo y comprueba que el analizador reporta lo indicado.

| Archivo | Debe aparecer |
|---|---|
| `corpus/python/py_errores.py` | Errores: nombre no definido (L9), `eval` (L13), SQL por f-string (L18), `os.getcwdd` (L23), variable sin usar (L27) |
| `corpus/python/py_malas_practicas.py` | Malas prácticas: credencial (L3), nombres (L6), anidamiento (L11), duplicado (L29), `except` genérico |
| `corpus/php/php_errores.php` | Errores: variable no definida, SQL con `$_GET` (crítico), función inexistente, división entre cero |
| `corpus/php/php_malas_practicas.php` | Credencial, nombres, anidamiento, duplicado, comparación `== true` |
| `corpus/java/JavaErrores.java` | 3 errores de compilación (tipos y símbolo inexistente) |
| `corpus/java/JavaMalasPracticas.java` | Credencial, nombres, anidamiento, duplicado, `catch` vacío |
| `corpus/*/py_limpio.py`, `php_limpio.php`, `JavaLimpio.java` | Sin errores ni malas prácticas |
| `corpus/python/py_estilo_ia.py` (y PHP/Java) | Indicios de IA «alto» por comentarios que repiten el código |
| `corpus/externo/java_multi/` (3 archivos) | Subidos juntos: sin errores. Solo `Main.java`: «contexto no disponible» |
| `corpus/python/py_syntax.py`, `php/php_sintaxis.php`, `java/JavaSintaxis.java` | Un solo error de sintaxis y aviso de análisis detenido |

## Limitaciones conocidas (para el reporte de QA)
- El Módulo 1 **no detecta** código de IA con estilo natural (docstrings, tipos): ver sección 8.4 del artículo.
- PHP depende de la versión del intérprete (8.3): sintaxis más nueva puede reportarse como error.
- La duplicación solo compara funciones del mismo archivo.
- El servicio gratuito se duerme tras 15 minutos sin uso; la primera petición tarda hasta ~1 minuto.
