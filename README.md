# sismoreel

Mide un reel segundo a segundo, como un sismógrafo: registra la sacudida, no predice terremotos.

Entra un video y sale un reporte HTML con el video sincronizado a una curva de atención estimada, el puntaje
del gancho (0–3 s), los segundos con riesgo de abandono y qué cambiar en cada uno. Corre en una laptop sin GPU.

## Instalar

Python 3.10 o superior. FFmpeg viene incluido en las dependencias.

```
git clone https://github.com/s7ex-j/sismoreel
cd sismoreel
pip install -e ".[texto]"
```

`[texto]` agrega la detección de texto en pantalla. Sin ese extra, el reporte avisa que esa señal no se midió.

## Usar

```
sismo analizar reel.mp4
sismo comparar v1.mp4 v2.mp4
sismo calibrar datos.csv --metrica ECR
```

Los reportes traen el video dentro (hasta 40 MB) y se abren sin internet. También se guarda un `.json` con las medidas.
Para usarlo desde Claude, copia `skills/sismoreel` a tu carpeta de skills.

## De dónde sale el número

| Señal | Peso | Qué mide |
|---|---|---|
| Novedad | 24 % | Tiempo desde el último corte o rótulo nuevo |
| Movimiento | 22 % | Desplazamiento de la imagen (flujo óptico), sin contar los cortes |
| Audio | 20 % | Volumen y golpes de sonido |
| Texto | 14 % | Tamaño del texto fijo; pierde efecto si no cambia |
| Foco | 10 % | Si lo llamativo está en un solo lugar (saliencia por residuo espectral) |
| Contraste | 10 % | Diferencia entre luces y sombras |

La curva es la suma de esos aportes y el gancho es su promedio en 0–3 s, con el primer segundo contado doble.
Las escalas son fijas para que dos versiones se puedan comparar.

## Qué no hace

- **Los pesos están elegidos a mano.** Todavía no se comprobaron con retención real; para eso es `calibrar`.
- No predice vistas ni viralidad.
- No entiende la historia. Un plano fijo que despierta curiosidad saldrá bajo aunque retenga.
- Detecta que aparece un rótulo, no lo que dice. Si cambian las palabras en el mismo lugar, puede no notarlo,
  y un cartel real que se queda quieto puede contar como rótulo.

## Estado

1. **Análisis local**: listo.
2. **Cerebral**, con TRIBE v2 en Colab: pendiente. Sus pesos son CC BY-NC 4.0 (uso no comercial).
3. **Calibración**: el comando funciona; falta correrlo con datos reales. Ver [docs/DATOS.md](docs/DATOS.md).
