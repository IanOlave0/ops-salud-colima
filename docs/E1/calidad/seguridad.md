# Seguridad del sistema de información

Revisión del 3 de diciembre de 2026, organizada por las tres propiedades de la
seguridad: confidencialidad, integridad y disponibilidad. Las dos herramientas
automáticas ahora corren en cada push (job `seguridad` de
`.github/workflows/pruebas.yml`).

## Resumen

| Control | Herramienta | Resultado | Evidencia |
|---|---|---|---|
| Secretos en el historial de Git | gitleaks 8.30.1, todas las ramas | **0 hallazgos** en 50 commits con cambios (51 sin merges) | `seguridad/gitleaks-historial.json` |
| Secretos en el árbol de trabajo | gitleaks `dir` | 0 hallazgos | Corrida local, mismo día |
| Vulnerabilidades de dependencias | pip-audit 2.10.1 sobre `requirements-e3.txt` | **0 vulnerabilidades** en 66 paquetes resueltos | `seguridad/pip-audit.json` |
| Tokens con el mínimo permiso | Revisión de flujos y código | El sistema no usa ningún token propio | Ver abajo |
| Respaldo de la capa Bronce | `src/calidad/probar_respaldo.py` | **Restauración probada:** 9 de 9 archivos idénticos | `respaldo.json` |

## Confidencialidad

- **Datos personales.** No se captura ningún dato de personas. Las fuentes públicas
  son agregadas (casos por estado, clima por ciudad, farmacias por municipio). Los
  registros de la unidad de salud no están en el repositorio: `.gitignore` excluye
  `datos_plata/`, `datos_oro/`, `cuarentena/`, `datos_privados/`, `.env` y `*.token`.
- **Publicación.** `src/e3/publicar_dataset.py` sólo acepta filas con `es_sintetico=1`
  (`test_rechaza_inventario_no_sintetico_sin_escribir`).
- **Contactos.** Las cartas de autorización y los datos de contacto viven en
  `contactos_info/`, fuera de Git.
- **Repositorio público.** El repositorio es público, así que cualquier secreto que
  entrara al historial quedaría expuesto. Por eso gitleaks revisa **todo** el
  historial (`fetch-depth: 0`), no sólo el último commit.

## Integridad

- La capa Bronce no se modifica nunca: el pipeline compara su SHA-256 antes y después
  (`bronce_intacto: true`, `test_bronce_intacto_byte_a_byte`).
- El dataset publicado se verifica contra `dataset/manifest.json` en cada push.
- El binario de gitleaks que baja el CI se verifica por SHA-256 antes de ejecutarse.
- Las dependencias se instalan por rango fijo y se auditan con pip-audit.

## Tokens y permisos

| Elemento | Permiso | ¿Es el mínimo? |
|---|---|---|
| `GITHUB_TOKEN` en `pruebas.yml` | `contents: read` | Sí: el CI sólo lee |
| `GITHUB_TOKEN` en `bronce.yml` | `contents: write` | Sí: necesita hacer commit de los datos nuevos. No tiene permisos de issues, PR ni paquetes |
| Permiso por defecto de los flujos del repositorio | `read` | Sí (configuración del repositorio, consultada con la API) |
| Secretos del repositorio (`secrets.*`) | Ninguno | No hay nada que proteger |
| Token del DENUE | No se usa | E2 descarga el archivo masivo oficial, que no pide token (`src/e2/descargar_denue.py`) |

Las fuentes de la captura (DGE y Open-Meteo) son abiertas y no piden llave.

## Disponibilidad y respaldo

**Respaldo.** La capa Bronce pública está versionada en Git. Su respaldo es el
remoto de GitHub más el clon de cada integrante (tres copias en dos lugares).

**Prueba de restauración.** El 3 de diciembre se clonó `origin/main` en una carpeta
temporal, como haría alguien que perdió su copia, y se comparó el SHA-256 de cada
archivo de `datos_crudos/` con la copia local:

```bash
python src/calidad/probar_respaldo.py --salida docs/E1/calidad/respaldo.json
# Respaldo origin/main (6c1a6b6) vs main: 9/9 archivos idénticos
```

Plata, Oro y cuarentena no se respaldan: se regeneran desde Bronce en unos 15 s, y
el CI lo comprueba en cada push.

**Lo que no cubre el respaldo.** Los registros reales de la unidad, cuando lleguen,
no deben ir a GitHub. Su respaldo será responsabilidad de la unidad (riesgo R-02
del plan SQA).

## Pendiente

- `main` no tiene protección de rama (hallazgo AI-02). Activarla es una decisión del
  equipo porque el bot de la captura escribe directo a `main`.
