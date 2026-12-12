# Roadmap de Magic Wizard

Ideas para los próximos días, ordenadas por prioridad. Cada ítem tiene un esfuerzo estimado (S: unas horas, M: un día, L: varios días).

## Estado actual (v0.4)

**Datos (`mtg_pipeline.py`)**
- Colecciones de Moxfield, Archidekt, ManaBox, Deckbox, TCGplayer, Dragon Shield, CSV genérico y texto, en uno o varios archivos
- Cartas en otros idiomas resueltas por Scryfall ID o set y número
- Scryfall (cartas), Scryfall Tagger (roles), EDHREC (recomendaciones) y Commander Spellbook (combos), con caché
- Decks ya armados excluidos de la colección disponible

**Constructor (`constructor.html` + `motor.js`)**
- Dos modos: populares (EDHREC) y solo mi colección (temas detectados en el texto del comandante)
- Cuotas de roles, brackets con reglas oficiales (Game Changers, destrucción masiva de tierras, turnos extra, combos de 2 cartas) y bracket máximo por comandante
- Parejas de comandantes (Partner, Partner with, Friends forever, Background, Doctor)
- Cartas fijas, excluidas, reemplazos sugeridos y buscador para fijar
- Combos en el deck, armables y a una carta; cuotas sin cumplir con sugerencias de compra
- Básicas de sobra o contadas, avisos de básicas faltantes
- Decks guardados, con exportar e importar y la opción de descontar sus cartas al armar otros
- Exportación para Moxfield, Archidekt, Arena / MTGO y texto por categorías
- Ranking progresivo para colecciones grandes

**Calidad**
- 33 pruebas automáticas sin red (`make test`): 13 del script y 20 del motor, con colecciones sintéticas variadas

---

## Principio: aplicación general

Magic Wizard tiene que servirle a cualquier jugador con cualquier colección, no solo a la colección con la que se probó. Cada feature nueva se valida contra eso: nada de nombres de cartas, sets, formatos de exportación ni supuestos de una colección en particular dentro de la lógica.

### Lo que era específico de una colección

| # | Qué | Problema | Esfuerzo |
|---|---|---|---|
| G1 | ✅ **Solo lee CSV de Moxfield** | Las columnas `Name`, `Count` y `Edition`, y la regla para descartar tokens (códigos de set como `tblc` o `amsh`), son de Moxfield. Faltan Archidekt, ManaBox, Deckbox, TCGplayer y una lista de texto plano (`1 Sol Ring`). Detectar el formato por las columnas y, en texto plano, descartar tokens según Scryfall y no según el código de set | M |
| G2 | ⏭️ **Hay que correr Python** (siguiente) | Un jugador cualquiera no va a instalar nada. La versión general debería ser una página web donde subes tu archivo y listo. Scryfall permite consultas desde el navegador (su endpoint `/cards/collection` resuelve 75 cartas por consulta, sin bajar 150 MB). Falta confirmar si EDHREC también lo permite; si no, haría falta un proxy pequeño o dejar el script como opción avanzada | L |
| G3 | ✅ **Las básicas se cuentan como cartas de la colección** | Mucha gente no registra sus básicas y las tiene de sobra. Agregar una opción "Tengo básicas ilimitadas", activada por defecto cuando la colección no trae básicas | S |
| G4 | ✅ **Exportación solo para Moxfield** | Copiar la lista en el formato de Archidekt, MTGO/Arena y texto plano | S |
| G5 | **Solo en español** | Interfaz en español e inglés, con el idioma del navegador por defecto. Los textos están hoy mezclados con el código: moverlos a un diccionario | M |
| G6 | ✅ **Los decks guardados viven en un navegador** | Exportar e importar decks guardados como archivo, para no depender del navegador ni del equipo | S |
| G7 | ✅ **Datos de prueba atados a una colección** | Las pruebas usan la colección del autor. Armar colecciones de prueba variadas: una pequeña de un solo color, una grande de varios colores, una sin básicas, una con cartas en otros idiomas, una con parejas de comandantes | M |
| G8 | ✅ **Rendimiento con colecciones grandes** | Probado con unas 650 cartas distintas. Una colección de 5.000 o 10.000 cartas y 500 comandantes posibles puede volver lento el ranking. Medirlo y, si hace falta, calcular el ranking en un Web Worker | M |
| G9 | ✅ **Cartas en otros idiomas** | Algunos exportadores dan el nombre impreso (por ejemplo, en español) y no el nombre en inglés. Resolver por nombre impreso o por set y número de coleccionista | M |

### Plan para G2 (versión web)

1. Confirmar desde un navegador si EDHREC (`json.edhrec.com`) y Commander Spellbook (`backend.commanderspellbook.com`) aceptan consultas de otra página (CORS). Scryfall sí las acepta.
2. Según eso, decidir entre una página 100 % estática o una página con un proxy pequeño para lo que no acepte CORS.
3. Pasar a JavaScript la lectura de colecciones, la resolución de nombres y las consultas, reutilizando las pruebas de `tests/` como especificación.
4. Publicar en GitHub Pages y dejar el script de Python como opción avanzada.

---

## Precisión del motor

Lo que más mejora la calidad de los decks.

| # | Feature | Por qué | Esfuerzo |
|---|---|---|---|
| 1 | ✅ **Roles con Scryfall Tagger** | Los roles salían de expresiones regulares y se equivocaban. Ahora salen de `otag:ramp`, `otag:draw`, `otag:removal` y `otag:board-wipe`, bajadas una vez por semana con la API de búsqueda | M |
| 2 | ✅ **Partner, Background y Friends Forever** | Hoy cada comandante va solo. Combinar parejas abre decks nuevos y cambia la identidad de color | M |
| 3 | ✅ **Combos con Commander Spellbook** | Detectar combos completos o a una carta de distancia en tu colección. También completa las reglas de bracket (los brackets 1 y 2 no permiten combos de dos cartas) | M |
| 4 | ✅ **Cartas fijas** | Poder fijar cartas que siempre entran, además de excluir. El resto del deck se arma alrededor | S |
| 5 | ✅ **Reemplazos sugeridos** | Al quitar una carta, mostrar 3 alternativas de tu colección con el mismo rol y curva parecida | S |
| 6 | **Elegir el tema a mano** | En "Solo mi colección", poder forzar un tema (por ejemplo Tokens o Villain) cuando el comandante tiene varios | S |

## Siguiente: varios decks y compras

| # | Feature | Por qué | Esfuerzo |
|---|---|---|---|
| 7 | **Portafolio de decks** | Armar varios decks a la vez sin repetir cartas y repartiendo las básicas. Ya existe la base: "Descontar las cartas de mis otros decks guardados". Falta optimizar el reparto entre varios decks a la vez | L |
| 8 | ✅ **Decks guardados** | Guardar los decks armados con nombre, fecha y ajustes, y compararlos entre versiones | M |
| 9 | **Lista de compras consolidada** | Juntar en una sola lista lo que falta para varios decks, ordenado por cuántos decks mejora cada carta | M |
| 10 | **Presupuesto** | "Tengo $30: ¿qué compro?". Elegir la combinación de cartas que más sube el puntaje de uno o varios decks sin pasarse del monto | M |
| 11 | **Precios en pesos** | Convertir USD a COP con una tasa configurable | S |
| 12 | **Exportar a tiendas** | Copiar la lista de compras en formato de Mana Pool, TCGplayer o Card Kingdom | S |

## Después: análisis del deck

| # | Feature | Por qué | Esfuerzo |
|---|---|---|---|
| 13 | **Base de maná por fuentes** | Calcular cuántas fuentes de cada color hacen falta según los símbolos y el turno en que se juegan (método de Frank Karsten), no solo en proporción a los símbolos | M |
| 14 | **Cantidad de tierras sugerida** | Recomendar el número de tierras según la curva y el ramp, en vez de un valor fijo | S |
| 15 | **Simulador de manos** | Robar manos de prueba y estimar la probabilidad de tener 3 tierras en el turno 3 o ramp en el turno 2 | M |
| 16 | **Puntaje de poder dentro del bracket** | Las reglas oficiales solo miden restricciones. Agregar un indicador de qué tan fuerte es el deck: velocidad, interacción, tutores, maná rápido | M |

## UI y UX

| # | Mejora | Detalle | Esfuerzo |
|---|---|---|---|
| A | **Imágenes de cartas** | Ver la carta al pasar el mouse. Funciona abriendo el HTML local. En el artifact no, porque bloquea imágenes externas: ahí habría que embeber miniaturas | M |
| B | **Vista visual del deck** | Alternar entre lista y cuadrícula de cartas agrupadas por rol | M |
| C | **Comparación lado a lado** | Ver la versión popular y la de solo mi colección en dos columnas, con las diferencias resaltadas | M |
| D | **Pestañas en móvil** | En pantallas pequeñas, pestañas "Comandantes" y "Deck" en vez de apilar todo | S |
| E | **Ordenar el ranking** | Hacer clic en las columnas para ordenar por encaje, cartas que tienes, bracket o color | S |
| F | ✅ **Buscador de cartas** | Agregar a mano cualquier carta de tu colección al deck (se hizo como "Fijar una carta") | S |
| G | **Aviso de datos viejos** | Mostrar cuándo se generó el JSON y avisar si tiene más de dos semanas | S |
| H | **Explicaciones en contexto** | Íconos de ayuda en roles, brackets y encaje que expliquen cómo se calcula cada uno | S |
| I | **Nombres en español** | Mostrar el nombre en español cuando la carta lo tenga en Scryfall | S |
| J | **Primer uso guiado** | Al abrir sin datos, un paso a paso con un JSON de demostración para probar la herramienta antes de correr el script | S |

## Técnico

- ✅ Separar la lógica del constructor (`AL`) en un archivo JS propio y escribir pruebas con Node.
- Versionar el formato de `datos_mtg.json` y validar la versión al cargarlo.
- ✅ Un `Makefile` con `make datos`, `make app` y `make test`.
- ✅ Una prueba de punta a punta con los datos simulados de `tests/` que se pueda correr antes de cada cambio.
- Nombres en otros idiomas sin set ni número: hoy quedan como no reconocidos. Se podrían buscar con la búsqueda de Scryfall por nombre impreso.
- Detectar automáticamente cuando Scryfall o EDHREC cambien de formato y mostrar un mensaje claro, como pasó con el JSONL de Scryfall.

## Pendientes abiertos

- **EDHREC para parejas.** Hoy las recomendaciones de una pareja son la unión de las de cada comandante. EDHREC tiene páginas propias para parejas que darían mejores sugerencias.
- **Combos en colecciones grandes.** Spellbook acepta hasta 600 cartas por consulta, así que las colecciones más grandes van en bloques, con dos repartos distintos. Un combo partido entre bloques se recupera por la lista de "a una carta", pero un combo de 4 o más piezas todavía se puede perder si los dos repartos lo parten mal. Una solución completa sería bajar la base de combos de Spellbook y cruzarla localmente.
- **Combos tempranos en bracket 3.** Las reglas piden evitar combos infinitos de 2 cartas tempranos en bracket 3. Hoy se permiten todos; se podría usar el `bracketTag` de Commander Spellbook para distinguirlos.
- ✅ **Verificar las etiquetas de Tagger.** Hecho con la primera corrida real: quedaron `ramp`, `draw`, `removal` y `board-wipe`.
- ✅ **Verificar Commander Spellbook.** Hecho: la API limita 100 resultados por página y 600 cartas por consulta, y el script ya lo maneja.

## Ideas sueltas

- Leer los decks ya armados directo desde Moxfield para no exportarlos a mano.
- Recomendar qué comandante comprar: el que mejor aprovecharía tu colección actual aunque no lo tengas.
- Marcar proxies y permitir excluirlos.
- Historial de la colección: qué cartas entraron desde la última corrida y qué decks mejoraron con ellas.
