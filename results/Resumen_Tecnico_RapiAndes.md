# RapiAndes AI - Net-IA

## Resumen técnico consolidado

Versión de consolidación: 0.9.17

### Descripción

Asistente multiagente para planificación
académica de rutas de reparto en Quito.

Integra recuperación aumentada por generación,
consultas normativas, localización de restaurantes,
optimización matemática, extracción multimodal,
prevalidación de jornadas y memoria conversacional.

### Resultados técnicos

| Indicador | Resultado |
|---|---:|
| Documentos normativos | 19 |
| Fichas de lugares | 120 |
| Vectores recuperados | 139 |
| Dimensión de embeddings | 3072 |
| Recuperación funcional | 9/9 |
| Seguridad final | 14/14 |
| Controles de seguridad | 65/65 |
| Controles de rendimiento | 43/43 |
| Distancia optimizada | 10.745521 km |
| Reducción de distancia | 51.4326% |
| Subtotal LLM | 103596 |
| Costo LLM equivalente | USD 0.03301150 |
| Reducción de tokens en seguridad | 7.9276% |

### Decisiones de ingeniería

- Ejecución en Google Colab por limitaciones
  de recursos del entorno local.
- Persistencia de evidencias en Google Drive.
- Recuperación vectorial con top-k igual a 3.
- Uso de Dijkstra y optimización de secuencias.
- Controlador híbrido determinista y generativo.
- Protección adicional mediante filtro de entrada.
- Separación de información académica y privada.

### Limitaciones

Los resultados corresponden a una simulación.

La seguridad se evaluó en escenarios definidos
y no constituye certificación para producción.

La estimación económica no es una factura real.

El subtotal de tokens no incluye todo el proyecto
ni los tokens del modelo de embeddings.

La publicación en GitHub y la entrega académica
definitiva permanecen pendientes de revisión.
