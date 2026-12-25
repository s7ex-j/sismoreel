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

- **Videos:** 300 de SnapUGC que no estén en `herramientas/snapugc_usados.txt`.
- **La fórmula 0.2 se confirma** si la correlación de su gancho con el ECR tiene un intervalo del 95 % por encima de cero
  y supera a la de `gancho v0.1`.
- **Se descarta** si el intervalo incluye el cero. En ese caso no se vuelven a mover los pesos con las mismas señales.
- Si la relación real fuera 0.20, 300 videos la detectarían 94 de cada 100 veces.

Todo esto son asociaciones entre videos de Snapchat: fijar la cámara o agregar texto no garantiza más retención, y falta
ver si vale en Instagram.
