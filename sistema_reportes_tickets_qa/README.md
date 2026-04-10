# Sistema de reportes de tickets QA

Este proyecto genera un dashboard interactivo a partir de un archivo Excel de demanda/certificaciones.

El flujo principal es:

```text
Excel original
↓
reporte_tickets_semanales.py
↓
reporte_tickets_semanales.csv
↓
generar_graficos_tickets.py
↓
reporte_tickets_graficos.html
```

## Archivos principales

- `servidor_reportes.py`: servidor web local con un indice de reportes. Permite subir el Excel y generar el CSV + dashboard automaticamente.
- `reporte_tickets_semanales.py`: lee el Excel, toma la hoja `Tickets Diarios` y genera el CSV semanal.
- `generar_graficos_tickets.py`: lee el CSV y genera el dashboard HTML interactivo.
- `assets/lau.png`: logo usado en la cabecera del dashboard.
- `ejemplos/reporte_tickets_semanales.csv`: CSV de ejemplo generado durante el desarrollo.
- `ejemplos/reporte_tickets_graficos.html`: dashboard HTML de ejemplo generado durante el desarrollo.
- `reportes_generados/`: carpeta donde el servidor guarda cada reporte nuevo generado desde el formulario.

## Datos usados del Excel

El reporte trabaja con la hoja:

```text
Tickets Diarios
```

Columnas usadas:

- `INSTITUCION`
- `SCTASK`
- `ANALISTA QA`
- `FECHA ASIGNACIÓN`

El conteo se hace por tickets `SCTASK`, agrupados por semana, analista QA e institucion. Por defecto se omiten duplicados del mismo ticket en la misma semana, analista e institucion.

## Ejecutar el servidor local

Desde esta carpeta:

```bash
python3 servidor_reportes.py --port 8020
```

Luego abrir en el navegador:

```text
http://127.0.0.1:8020/
```

En la pagina veras una tabla de reportes. Para usar el reporte:

1. Haz clic en la fila `Dashboard de tickets QA` o en el boton `Generar reporte`.
2. Se abrira el formulario para subir el Excel original.
3. Selecciona el archivo `.xlsx`.
4. Haz clic en `Generar reporte`.
5. El servidor generara una carpeta nueva dentro de `reportes_generados/` con:
   - `reporte_tickets_semanales.csv`
   - `reporte_tickets_graficos.html`
   - una copia del Excel cargado

## Generar manualmente sin servidor

Tambien puedes ejecutar el flujo por comandos:

```bash
python3 reporte_tickets_semanales.py --excel "/ruta/al/archivo.xlsx" --salida reporte_tickets_semanales.csv
python3 generar_graficos_tickets.py --csv reporte_tickets_semanales.csv --salida reporte_tickets_graficos.html
```

## Dashboard

El HTML generado incluye:

- Filtro por analista QA
- Filtro por semana
- Filtro por mes
- Filtro por institucion
- Busqueda de analista
- Cards por institucion con conteo dinamico
- Grafico por semana, analista o institucion
- Ranking de analistas
- Ranking de instituciones
- Matriz de tickets por semana y analista
- Leyenda de semanas con rango de fechas

## Dependencias

No requiere instalar librerias externas. Usa solo Python 3 y librerias estandar.
