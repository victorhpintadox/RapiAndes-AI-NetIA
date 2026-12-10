# RapiAndes AI — Net-IA

Asistente multiagente para la planificación
académica de rutas de reparto en Quito, Ecuador.

## Descripción

RapiAndes AI integra agentes especializados
en normativa, localización de restaurantes,
optimización matemática de rutas, extracción
multimodal y prevalidación de jornadas.

El proyecto fue desarrollado en Google Colab
debido a las limitaciones de recursos del
entorno local.

## Tecnologías

- Python
- Google Gemini
- LangChain
- LangGraph
- ChromaDB
- NetworkX
- OSMnx
- Folium
- NumPy
- Pandas

## Arquitectura

```mermaid
flowchart TD
    U[Usuario] --> H[Hardening Python]
    H --> C[Controlador híbrido]
    C --> O[Orquestador LangChain]
    O --> N[Agente normativa]
    O --> L[Agente lugares]
    O --> R[Motor de rutas]
    O --> V[Consulta multimodal]
    O --> A[Prevalidación jornada]
    N --> DB[ChromaDB]
    L --> DB
    R --> D[Dijkstra y optimización]
    D --> F[Visualización Folium]
```

## Modelos utilizados

- LLM: gemini-3.1-flash-lite.
- Embeddings: gemini-embedding-2-preview.
- Dimensión vectorial: 3072.
- Top-k seleccionado: 3.

## Resultados principales

| Indicador | Resultado |
|---|---:|
| Documentos normativos | 19 |
| Fichas de lugares | 120 |
| Vectores | 139 |
| Integración funcional | 12/12 |
| Recuperación funcional | 9/9 |
| Evaluación adversarial final | 14/14 |
| Controles de seguridad | 65/65 |
| Distancia de línea base | 22.125 km |
| Distancia optimizada | 10.746 km |
| Reducción de distancia | 51.43% |
| Tiempo estimado de reparto | 70.39 min |
| Pedidos simulados | 5 |
| Tokens LLM documentados (5 evaluaciones) | 103596 |
| Costo LLM equivalente (5 evaluaciones) | USD 0.0330115 |

## Evaluación RAG

Se utilizaron conjuntos de evaluación históricos
para seleccionar top-k igual a 3.

La reducción de contexto frente a top-k igual
a 5 fue de 37.76% para normativa y 39.96%
para lugares.

El recall obtenido con top-k igual a 3 fue
1.0 en ambos conjuntos evaluados.

Estos valores no garantizan el mismo resultado
para consultas no incluidas en la evaluación.

## Estructura

- src/: módulos técnicos seleccionados.
- src/agentes/: definiciones originales.
- docs/: documentación del entorno.
- results/: indicadores y trazabilidad.
- assets/: gráficos de evaluación.
- requirements.txt: versiones observadas.
- manifest.json: inventario e integridad.

## Instalación y reproducibilidad

Consultar requirements.txt para conocer
las versiones utilizadas en el entorno Colab.

La instalación limpia aún no está certificada.

Las definiciones originales de agentes necesitan
la inicialización de clientes, catálogos,
herramientas, memoria y bases vectoriales.

El arranque funcional requiere el paquete privado
de recuperación y los archivos autorizados
del proyecto original.

Este repositorio candidato no incluye todos
los datos necesarios para una ejecución autónoma.

El mecanismo privado de arranque se entrega
separadamente para evaluación autorizada.

## Seguridad

El proyecto incorpora una capa determinista
de protección de instrucciones internas
y credenciales.

Las pruebas adversariales se realizaron
sobre la interfaz conversacional protegida.

No se autorizan registros ni asignaciones reales.

## Resultados visuales

### Optimización de rutas

![Optimización](assets/03_optimizacion_rutas.png)

### Consumo de tokens

![Tokens](assets/01_consumo_tokens.png)

### Costos equivalentes

![Costos](assets/02_costos_llm.png)

### Evaluación del contexto RAG

![Top-k](assets/04_evaluacion_topk.png)

## Limitaciones

- Simulación académica.
- Cobertura geográfica no certificada.
- Seguridad evaluada en casos definidos.
- Sin autenticación de usuarios para producción.
- Costo estimado, no facturación real.
- Subtotal de tokens de cinco evaluaciones.
- Sin cuantificación completa de embeddings.
- La memoria se pierde al reiniciar el kernel.
- Cartografía dependiente de recursos web.

## Equipo

Net-IA.

## Video de demostración

Pendiente de incorporar el enlace definitivo.

## Estado de publicación

Candidato académico pendiente de revisión final
de código, datos personales y permisos de uso.


## Estado de dependencias — v0.9.20

Durante el cierre se verificaron 12 de las
13 dependencias previstas.

OSMnx no estaba instalado en el entorno
recuperado. Se documenta separadamente en
requirements-geo.txt.

La optimización matemática validada utiliza
datos y matrices persistentes.

No se ha ejecutado una instalación limpia
completa ni una reconstrucción geoespacial
desde este repositorio.

El archivo requirements.txt registra
versiones observadas, no un lockfile completo.

## Control de versiones

- v0.9.14: interfaz funcional protegida.
- v0.9.15: evaluación adversarial final.
- v0.9.16: rendimiento y costos.
- v0.9.17: evidencias consolidadas.
- v0.9.20: candidato de entrega.

## Estado académico

Repositorio pendiente de publicación,
validación de reproducibilidad y enlace
al video demostrativo.


## Consolidación final de ingeniería

Versión del candidato: 0.9.25.

| Indicador | Resultado |
|---|---:|
| Reproducibilidad local | 57/57 |
| Runtime funcional independiente | 38/38 |
| Pruebas funcionales independientes | 5/5 |
| Bootstrap persistente | 43/43 |
| Auditoría automática del candidato anterior | 53/53 |
| Hallazgos automáticos del candidato anterior | 0 |
| Tokens de entrada reportados | 106118 |
| Tokens de salida reportados | 6355 |
| Subtotal LLM de seis evaluaciones | 112473 |
| Costo LLM equivalente | USD 0.03606200 |
| Tiempo de arranque persistente | 42.492590 s |

El subtotal LLM es parcial. No se incluye el
consumo total de embeddings ni la factura real.

## Reproducibilidad

Se validó la reconstrucción del asistente
en procesos Python independientes sobre Colab.

El arranque persistente se entrega por un canal
privado autorizado, separado de este repositorio.

La instalación limpia no fue validada.

El modo interactivo del nuevo bootstrap
permanece pendiente de prueba.

## Estado de entrega

- Desarrollo técnico validado en su alcance.
- Auditoría automática completada.
- Revisión humana de privacidad pendiente.
- Permisos de publicación pendientes.
- Enlace al video demostrativo pendiente.

Este proyecto corresponde exclusivamente
a una simulación académica.
