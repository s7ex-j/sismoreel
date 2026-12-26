# sismoreel

Mide un reel segundo a segundo, como un sismógrafo: registra la sacudida, no predice terremotos.

Entra un video y sale un reporte HTML con el video sincronizado a una curva de atención estimada, el puntaje
del gancho (0–3 s), los segundos con riesgo de abandono y qué cambiar en cada uno. Corre en una laptop sin GPU.

## Instalar

Python 3.10 o superior. FFmpeg viene incluido en las dependencias.

```
git clone https://github.com/s7ex-j/sismoreel
cd sismoreel
pip install -e ".[texto,contenido]"
```

- `[texto]` detecta el texto en pantalla.
- `[contenido]` agrega la nota de contenido con CLIP. Instala PyTorch y, la primera vez, baja el modelo de Hugging Face
  (varios cientos de MB). No necesita GPU.

Sin un extra, la herramienta funciona igual y avisa qué no midió.

## Usar

```
sismo analizar reel.mp4
sismo comparar v1.mp4 v2.mp4
sismo calibrar datos.csv --metrica ECR
```

Los reportes traen el video dentro (hasta 40 MB) y se abren sin internet. También se guarda un `.json` con las medidas.
Para usarlo desde Claude, copia `skills/sismoreel` a tu carpeta de skills.

## De dónde salen los números

**Contenido (0–5 s).** CLIP resume lo que se ve y un modelo entrenado con videos de SnapUGC lo ubica frente a 291 que no
vio: un 70 supera a 70 de cada 100. Es lo que mejor predice la retención, pero no dice por qué.

**Curva y gancho (0–3 s).** Explican cada segundo con medidas simples:

| Señal | Peso | Qué mide |
|---|---|---|
| Estabilidad | 30 % | Qué tan quieta está la imagen (flujo óptico), sin contar los cortes |
| Texto | 30 % | Tamaño del texto fijo; pierde efecto si no cambia |
| Audio | 15 % | Volumen y golpes de sonido |
| Contraste | 15 % | Diferencia entre luces y sombras |
| Novedad | 10 % | Tiempo desde el último corte o rótulo nuevo |

La curva es la suma de esos aportes y el gancho es su promedio en 0–3 s, con el primer segundo contado doble.
Las escalas son fijas para que dos versiones se puedan comparar.

## Qué no hace

- **Acierta más que el azar, no siempre.** Entre dos videos, el contenido acierta cuál retiene más el 65 % de las veces y
  el gancho el 58 %. Se comprobó en videos nuevos de Snapchat, no en Instagram. Ver [docs/RESULTADOS.md](docs/RESULTADOS.md).
- No predice vistas ni viralidad.
- No entiende la historia. Un plano fijo que despierta curiosidad saldrá bajo aunque retenga.
- Detecta que aparece un rótulo, no lo que dice. Si cambian las palabras en el mismo lugar, puede no notarlo,
  y un cartel real que se queda quieto puede contar como rótulo.

## Estado

1. **Análisis local**: listo.
2. **Contenido con CLIP**: listo, comprobado con videos apartados.
3. **Calibración**: dos rondas hechas con 1200 videos de SnapUGC. Falta comprobarlo con reels de Instagram.
4. **Cerebral**, con TRIBE v2 en Colab: experimento pendiente. Solo entra si mejora a CLIP. Sus pesos son CC BY-NC 4.0
   (uso no comercial).
