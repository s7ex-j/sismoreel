---
name: sismoreel
description: Analiza un reel o video corto segundo a segundo (gancho, ritmo, audio, texto, riesgo de abandono) o compara versiones con el comando sismo. Usar cuando pidan revisar, analizar o comparar un reel antes de publicarlo.
---

# sismoreel

1. Comprueba que el comando existe con `sismo --help`. Si falta, instálalo desde el repo: `pip install -e ".[texto]"`.
2. Un video: `sismo analizar VIDEO`. Dos o tres versiones: `sismo comparar V1 V2`.
3. Entrega el `.sismo.html`. Para citar cifras, léelas del `.sismo.json` que queda al lado; no las estimes.
4. Mira tú los cuadros de los segundos marcados antes de aconsejar. La herramienta mide estímulo, no historia:
   una pausa o un plano fijo a propósito pueden salir como riesgo sin ser un problema.

## Al explicar el resultado

- Empieza por el gancho y por el tramo más largo con riesgo.
- Di qué señal baja el número y qué cambio concreto lo subiría.
- Aclara que los pesos no están calibrados con retención real.
- No prometas vistas ni viralidad, ni uses el puntaje como nota de calidad.
- Entre dos versiones, una diferencia de menos de 5 puntos no alcanza para elegir.
