# Resultados de la calibración

## Ronda 1: 200 videos de SnapUGC (25 de diciembre de 2026)

La fórmula de la versión 0.1 no servía: su gancho casi no se relacionaba con el ECR, la proporción de público que
pasa de 5 segundos (Spearman 0.07, intervalo del 95 % de −0.07 a 0.20).

| Señal (0–3 s) | Spearman con el ECR | Intervalo del 95 % | ECR medio, cuarto más bajo → más alto |
|---|---|---|---|
| Movimiento | −0.22 | −0.36 a −0.07 | 61 % → 43 % |
| Texto | +0.19 | +0.05 a +0.33 | 41 % → 55 % |
| Contraste | +0.19 | +0.05 a +0.32 | 47 % → 58 % |
| Audio | +0.16 | +0.02 a +0.28 | 44 % → 52 % |
| Foco | −0.04 | −0.18 a +0.10 | |
| Novedad | +0.01 | −0.14 a +0.16 | |

- **El movimiento va al revés de lo supuesto.** Se repite en las dos mitades y aguanta la corrección por haber probado
  15 medidas (p = 0.02). Mide cuánto se desplaza la imagen, así que incluye la cámara temblorosa; no equivale a que un
  corte o una animación resten.
- **El texto suma.** Medido en todo el video da +0.23, se repite en las dos mitades y aguanta la corrección (p = 0.01).
- **Contraste y audio apuntan a favor**, pero no aguantan esa corrección.
- **Foco no aporta.** Novedad casi no varía en 3 segundos; en todo el video da +0.15, tampoco concluyente.

## Fórmula 0.2

Estabilidad (lo contrario de movimiento) 30, texto 30, audio 15, contraste 15, novedad 10. Los pesos se redondearon a
mano a partir de la tabla. En esos mismos 200 videos el gancho llega a 0.31 (0.17 a 0.43) y ordena bien el 61 % de los
pares; adivinar da 50 %. **Ese número es optimista**, porque los pesos se eligieron mirando estos videos. Una estimación
más prudente, un modelo con seis señales ajustado y probado en videos distintos dentro de la muestra, da cerca de 0.25.

## Ronda 2: prueba acordada antes de medir

Escrita el 25 de diciembre de 2026, sin haber medido ninguno de estos videos. La hace `herramientas/ronda2.py`.

- **Videos:** 1000 de SnapUGC, al azar, que no estén en `herramientas/snapugc_usados.txt`. Se miden los 5 primeros
  segundos. 3 de cada 10, elegidos por su Id, quedan apartados como examen.
- **Prueba 1, la fórmula 0.2, sin tocarla, en los 1000.** Se confirma si la correlación de su gancho con el ECR tiene un
  intervalo del 95 % por encima de cero y supera a la de la fórmula 0.1. Si no, no se vuelven a mover los pesos con las
  mismas señales.
- **Prueba 2, CLIP.** Aprende con los videos no apartados y se examina una sola vez con los apartados. Se agrega a
  sismoreel si su correlación y su ventaja sobre el gancho 0.2 tienen, las dos, un intervalo por encima de cero.
- **Las señales se quedan en la predicción** junto a CLIP solo si la mejoran con un intervalo por encima de cero. Aunque no
  la mejoren, siguen en el reporte: dicen qué pasa en cada segundo, y CLIP no.
- No se miran resultados hasta terminar.

### Resultado (25 de diciembre de 2026)

Se midieron los 1000 videos sin perder ninguno. Las dos pruebas se cumplieron con las reglas de arriba.

| Predicción | Videos | Spearman con el ECR | Intervalo del 95 % | Pares bien ordenados |
|---|---|---|---|---|
| Gancho 0.1 | 1000 | +0.11 | +0.05 a +0.17 | 54 % |
| **Gancho 0.2** | 1000 | **+0.25** | +0.19 a +0.31 | 58 % |
| **CLIP** | 291 del examen | **+0.43** | +0.33 a +0.53 | 65 % |
| CLIP + señales | 291 del examen | +0.46 | +0.36 a +0.56 | 66 % |

- **Prueba 1: la fórmula 0.2 se confirma.** El 0.25 coincide con la estimación prudente de la ronda 1; el 0.31 era
  optimista. El cuarto con mejor gancho retuvo de media al 60 % y el peor al 41 %.
- **Prueba 2: CLIP se agrega.** Supera al gancho 0.2 por 0.18 (0.06 a 0.30). El cuarto que CLIP pone arriba retuvo al
  63 % y el de abajo al 29 %. Con las métricas barajadas, el mismo procedimiento da 0.00.
- **Sumar las señales a CLIP no lo mejora de forma clara** (+0.02, de −0.00 a +0.05). Quedan en el reporte para explicar
  cada segundo, no en la nota de contenido.
- Texto, audio y contraste ayudan y el movimiento resta, otra vez. Foco y novedad siguen sin relación clara.

Cuánto fiarse al comparar dos videos con la nota de contenido (análisis posterior, no estaba acordado):

| Diferencia entre las notas | Acierta cuál retiene más |
|---|---|
| Menos de 5 puntos | 52 % |
| 5 a 15 | 55 % |
| 15 a 30 | 62 % |
| 30 a 50 | 67 % |
| Más de 50 | 78 % |

Todo esto son asociaciones entre videos de Snapchat: fijar la cámara, agregar texto o parecerse a los videos de arriba no garantiza más retención, y falta
ver si vale en Instagram.
