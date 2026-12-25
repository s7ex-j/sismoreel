# Datos para calibrar

La cuenta @s7ex.git todavía no tiene vistas suficientes, así que la calibración parte de datos públicos.
Revisado el 25 de diciembre de 2026.

| Fuente | Qué trae | Para qué sirve | Límite |
|---|---|---|---|
| [SnapUGC](https://github.com/dasongli1/SnapUGC_Engagement) (ECCV 2024) | 90 000 videos cortos de Snapchat con ECR (probabilidad de ver más de 5 s) y NAWP (porcentaje visto, normalizado) | Calibrar el **gancho** | Muchos enlaces de Snap pueden haber caducado; el cuaderno usa como respaldo una copia no oficial en Hugging Face (`tcm03/SnapUGC_0..3`). El repo no declara licencia |
| [Mr. HiSum](https://github.com/MRHiSum/MR.HiSum) (NeurIPS 2023) | 31 892 videos de YouTube con la curva "lo más repetido" | Calibrar la **forma de la curva** | Videos largos; mide repeticiones, no abandono. Datos CC BY 4.0, código solo académico |
| [Fast Data](https://dev.to/fast_data_asap/i-posted-20-short-data-videos-rendered-from-code-every-video-over-25-seconds-died-and-half-the-4f84) | Una cuenta nueva que publica su retención de TikTok Studio en 5 videos | Referencia de una cuenta chica con videos hechos por código | 5 videos: no alcanza para calibrar |

## Cuidado con el CSV de ejemplo de SnapUGC

`ECR_inference/submission_baseline.csv` parece traer el ECR de los 10 videos de muestra, pero son
**predicciones del modelo de los autores**. `val_data.csv` no incluye la métrica. No usar ninguno para calibrar.

## Pasos

`python herramientas/armar_cuaderno.py` crea `sismoreel-colab.ipynb`, un cuaderno con el código dentro.
Se sube a Colab y se corren sus celdas en orden:

1. Instala sismoreel.
2. Comprueba qué columnas trae SnapUGC y cuántos enlaces siguen vivos.
3. Baja una muestra al azar (300 videos por defecto, sin repetir los ya usados).
4. Mide los videos y los cruza con el ECR. Si se corta, retoma donde quedó.
5. Descarga los resultados.

Una señal solo cuenta si se repite en las dos mitades de la muestra por separado. Con las que no, los pesos no se tocan.

Lo que funcione en Snapchat es un punto de partida, no una prueba de que funcione en Instagram.
