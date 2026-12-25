# Qué dice la evidencia y qué cambia en sismoreel

Lo que se ve en pantalla predice mejor el gancho que la respuesta cerebral estimada con TRIBE, y mucho mejor que
las medidas simples de sonido o de texto. Aun así, el mejor resultado conocido ordena bien unos 7 de cada 10 pares
de videos: alcanza para comparar versiones, no para anunciar un éxito. Revisado el 25 de diciembre de 2026.

## Qué se puede predecir

### El techo actual

El gancho se puede estimar solo con el contenido, pero con un límite claro. En SnapUGC, el modelo original alcanza
una correlación de 0.675 con la proporción que pasa de 5 segundos ([Li 2024](https://doi.org/10.48550/arXiv.2410.00289)),
y el ganador del concurso de 2025 llegó a 0.707 con modelos multimodales grandes
([Sun 2025](https://doi.org/10.48550/arXiv.2508.02516) (not read in full);
[Li 2025](https://doi.org/10.48550/arXiv.2509.02969) (not read in full)). La calidad técnica de la imagen casi no
ayuda: los medidores de calidad ya existentes correlacionan entre 0.07 y 0.31 con el tiempo de reproducción
([Li 2024](https://doi.org/10.48550/arXiv.2410.00289)).

### El arranque pesa más que el resto

Quien pasa los primeros segundos suele quedarse. En SnapUGC, pasar de 5 segundos y el porcentaje visto correlacionan
0.926 ([Li 2024](https://doi.org/10.48550/arXiv.2410.00289)). MuseOn, una empresa del rubro, informa 0.83 en 10 000
videos de TikTok, con una mediana de 56 % de público a los 3 segundos y 44 % a los 5
([artículo](https://www.museon.ai/blog/hooked-or-skipped)); no publica sus datos.

### Qué acompaña a un buen gancho

El trabajo más útil para este proyecto es un repositorio abierto, no un artículo revisado por pares:
[Neuro-engagement-forecasts](https://github.com/RehanKrish21/Neuro-engagement-forecasts) (licencia MIT), con 1340
videos de SnapUGC y una confirmación con 595 nuevos. La tabla compara el cuarto más alto con el más bajo de cada rasgo
en los primeros 5 segundos (en silencio, voz y texto, con y sin el rasgo cuando la mayoría vale cero).

| Rasgo del arranque | Diferencia en público que se queda | Se repitió en los 595 nuevos |
|---|---|---|
| Imagen tipo meme | +22 puntos | sí |
| Texto en pantalla | +11 a +16 | sí |
| Deporte | +14 | sí |
| Primer segundo con volumen alto | +11 | sí |
| Cambio visual | +9 | sí |
| Silencio en los 2 primeros segundos | −12 | sí |
| Tardar en empezar a hablar | −10 | sí |
| Primer plano de una cara | −9 | sí |

Son asociaciones entre videos de Snapchat, no efectos: agregar texto a un video no garantiza que retenga más.

### Más estímulo no siempre es mejor

La estimulación parece tener un punto óptimo. En 1200 reels de Instagram, la relación entre carga sensorial y la suma
de vistas, likes y comentarios tiene forma de U invertida, y volvió a aparecer en otros dos conjuntos de videos
([Xue 2026](https://doi.org/10.48550/arXiv.2604.19995), prepublicación). Eso contradice la curva actual de sismoreel, que
siempre premia más movimiento, más cortes y más volumen. Con anuncios de televisión, cada corte dispersa la mirada
del público, y las imágenes con un solo sujeto al centro la concentran
([Ye 2026](https://doi.org/10.48550/arXiv.2605.29302), prepublicación): respalda medir el foco, aunque ese estudio no
midió abandono.

## La capa cerebral

### El hallazgo original es pequeño

La idea se apoya en 36 personas y 36 videos de naturaleza de uno a tres minutos. El accumbens en los primeros 4
segundos correlacionó 0.46 con las vistas, y la ínsula anterior −0.37 con el porcentaje visto; para ese porcentaje,
lo que hacían los participantes predijo mejor que su cerebro ([Tong 2020](https://doi.org/10.1073/pnas.1905178117)).

### TRIBE todavía no lo reproduce

Las pruebas con TRIBE dan resultados débiles o nulos. En 48 videos de YouTube, su señal global no predijo los momentos
más repetidos: 0.058, con un intervalo que incluye el cero, y tampoco superó al volumen del audio
([Sahu 2026](https://doi.org/10.48550/arXiv.2607.01400), prepublicación). En SnapUGC sí aportó algo: el repositorio
citado obtuvo 0.29 en 846 videos frente a 0.18 de la duración y el título. Pero los modelos de imagen y audio que TRIBE
usa por dentro llegaron a 0.43, y CLIP, que solo mira la imagen, a 0.54 en videos nuevos.

El accumbens tampoco está al alcance. El artículo de TRIBE v2 describe un modelo subcortical, con puntajes dos a tres
veces menores que en la corteza ([d'Ascoli 2026](https://doi.org/10.48550/arXiv.2605.04326)), pero la guía del
repositorio solo ofrece predicciones de la corteza; para lo subcortical hay código de entrenamiento.

## Qué cambia en el proyecto

1. **Agregar una capa de contenido con CLIP antes que la cerebral.** Es lo que mejor predice y no exige aceptar la
   licencia de LLaMA. El repositorio citado publica su modelo ya entrenado; hay que comprobarlo antes de usarlo.
2. **Dejar TRIBE como experimento.** Solo se queda si mejora lo que ya predice CLIP con videos que no se usaron para
   ajustar. Sus pesos son CC BY-NC 4.0: no sirven para un producto comercial.
3. **Revisar los pesos con la muestra de Colab.** Se espera que suban texto, volumen inicial y silencio. Foco y
   contraste no tienen respaldo directo. Con señales simples lo esperable es una correlación cercana a 0.2.
4. **Probar un punto óptimo** para movimiento, cortes y volumen, en vez de "más es mejor".
5. **Cuidar la muestra.** El repositorio citado vio resultados distintos cuando solo usó enlaces que seguían vivos. Por
   eso el cuaderno completa los que faltan con una copia no oficial de Hugging Face.
6. **Usar el skip rate de Instagram** como métrica propia: la parte de las reproducciones iniciales que se salta el reel
   en los 3 primeros segundos, la misma ventana del gancho de sismoreel. La curva de retención se ve en la aplicación,
   pero no sale por la API.

## Cómo saber si va bien

Cada señal nueva debe mejorar a las anteriores en videos que nunca se usaron para ajustar. Conviene escribir antes de
medir qué resultado contaría como fracaso. La referencia mínima es adivinar solo con duración y título (0.13 a 0.21);
la meta realista, acercarse a 0.54.

Lo que falta por saber es si algo de esto vale en Instagram y para tu público. Todos los números del gancho vienen de
Snapchat, y no encontré un conjunto público con la retención segundo a segundo de videos cortos.

Coverage: los artículos leídos llegaron como resumen automático de su texto completo, así que conviene revisar una
cifra exacta en el original antes de citarla. No se pudo comprobar si hay retractaciones de las prepublicaciones de
arXiv, ni abrir dos estudios sobre caras y ganchos en anuncios.
