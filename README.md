# Magic Wizard

Genera decks de Commander a partir de tu colección de Magic. Funciona con cualquier colección y con los exportadores más comunes.

Son dos piezas:

1. **`mtg_pipeline.py`**: lee tu colección, la cruza con Scryfall (identidad de color, legalidad, tipo, texto), Scryfall Tagger (roles), EDHREC (qué cartas juega la comunidad con cada comandante) y Commander Spellbook (combos), y genera `datos_mtg.json`.
2. **`constructor.html`** + **`motor.js`**: página que carga ese JSON, rankea los comandantes que mejor aprovechan tu colección y arma el deck con cuotas ajustables. Funciona sin servidor: ábrela en el navegador o úsala como artifact en Claude. La lógica vive en `motor.js` (sin DOM, se prueba con Node) y la interfaz en `constructor.html`; los dos archivos van juntos.

## Estructura del repo

| Archivo | Qué es |
|---|---|
| `mtg_pipeline.py` | Script que genera `datos_mtg.json` a partir de tu colección |
| `constructor.html` | Interfaz del constructor de decks (se abre en el navegador) |
| `motor.js` | Lógica del constructor: puntajes, temas, brackets, combos, exportación. La usan `constructor.html` y las pruebas |
| `Makefile` | Atajos: `make datos`, `make app`, `make test` |
| `tests/` | Pruebas automáticas y datos de prueba (ver [Pruebas](#pruebas)) |
| `README.md`, `ROADMAP.md` | Esta guía y el plan de trabajo |

Se generan al usarlo y no se versionan: `cache_mtg/` (caché de Scryfall, Tagger, EDHREC y Spellbook), `datos_mtg.json`, y tus archivos en `data/` (colección) y `decks/` (decks que no quieres desarmar).

## Requisitos

- **Python 3.9 o superior**, sin librerías extra, para el script.
- **Un navegador** para el constructor. No necesita servidor ni internet una vez generado el JSON.
- **Node.js 18 o superior**, solo para correr las pruebas del motor (`brew install node`).

## Uso

1. Exporta tu colección como CSV o como lista de texto (ver [formatos](#formatos-de-colección)) y guárdala en `data/`.
2. Genera los datos y abre el constructor:

```bash
make datos
make app
```

3. En la página, arrastra `datos_mtg.json` a la barra de arriba.

| Comando | Qué hace |
|---|---|
| `make datos` | Corre el script con los archivos de `data/` y, si existen, excluye las cartas de los decks en `decks/` |
| `make app` | Abre `constructor.html` en el navegador |
| `make test` | Corre todas las pruebas, sin red |

Sin `make`, los mismos pasos son:

```bash
python3 mtg_pipeline.py --coleccion data/Coleccion.csv
open constructor.html
```

Puedes pasar varios archivos a `--coleccion` y se suman. Si tienes decks armados que no quieres desarmar, exporta sus listas (en texto o CSV), guárdalas en `decks/` y agrega `--excluir`:

```bash
python3 mtg_pipeline.py --coleccion data/Coleccion.csv --excluir decks/*.txt
```

### Formatos de colección

El script detecta el formato por las columnas del archivo:

| Origen | Cómo exportar |
|---|---|
| Moxfield | Collection → More → Export → CSV |
| Archidekt | Collection → Export → CSV |
| ManaBox | Collection → Export → CSV |
| Deckbox | Inventory → Export → CSV |
| TCGplayer app | Collection → Export → CSV |
| Dragon Shield | Export → CSV |
| Cualquier CSV | Con una columna de nombre (`Name`, `Card Name`...) y opcionalmente una de cantidad (`Count`, `Quantity`...). Acepta coma, punto y coma o tabulador |
| Lista de texto | `1 Sol Ring`, `1x Sol Ring (CMR) 472 *F*`, `Sol Ring`, listas de Arena o Archidekt con secciones y categorías |

Los tokens, emblemas y cartas de arte se descartan con los datos de Scryfall. Las cartas que el script no reconoce aparecen al final de la salida.

**Cartas en otros idiomas.** Si el archivo trae el nombre impreso (por ejemplo "Anillo Solar" en vez de "Sol Ring"), el script la busca en Scryfall por su Scryfall ID o por el set y el número de colección, que traen casi todos los exportadores. En listas de texto funciona con el formato `1 Anillo Solar (CMR) 472`. Si no hay ni ID ni set y número, la carta queda como no reconocida.

La primera vez descarga el bulk de Scryfall (unos 150 MB), las etiquetas de roles de Scryfall Tagger y consulta EDHREC para cada comandante posible de tu colección, así que tarda unos minutos. Todo queda en `cache_mtg/`: Scryfall y Tagger se renuevan cada 7 días y EDHREC cada 14.

### Opciones del script

| Opción | Qué hace |
|---|---|
| `--coleccion` | Uno o varios archivos de colección, en cualquiera de los formatos de arriba (obligatorio) |
| `--excluir` | Listas de decks ya armados, en texto o CSV: sus cartas no se usan en decks nuevos |
| `--salida` | Nombre del JSON de salida (por defecto `datos_mtg.json`) |
| `--cache` | Carpeta de caché (por defecto `cache_mtg`) |
| `--max-comandantes` | Límite de comandantes a consultar en EDHREC (por defecto 250) |
| `--sin-red` | No descarga nada, usa solo la caché |
| `--scryfall-archivo` | Usa un `oracle-cards.json` que ya tengas |
| `--sin-tagger` | No usa Scryfall Tagger: detecta los roles solo por el texto de las cartas |
| `--sin-combos` | No consulta Commander Spellbook |

## Dos modos

- **Populares (EDHREC)**: ordena los comandantes por cuántas de las cartas más jugadas con ellos tienes, y arma el deck priorizando esas cartas.
- **Solo mi colección**: ignora a la comunidad. Detecta los temas de cada comandante en su texto (tokens, contadores +1/+1, artefactos, equipos, hechizos, sacrificio, cementerio, ganar vida, ataque, tierras, tesoros, tribus como Hero o Dwarf, etc.), cuenta cuántas cartas tuyas en sus colores respaldan cada tema y arma el deck por esa sinergia. Muestra cuántas cartas comparte con la versión popular.

## Cómo arma el deck

1. Toma las cartas que tienes libres, legales en Commander y dentro de la identidad de color del comandante.
2. Les da un puntaje. En modo popular: si EDHREC las recomienda, pesa la sinergia y el % de decks que las juegan. Si no, usa coincidencias de tipos de criatura y temas (tokens, contadores +1/+1, artefactos, etc.) con el texto del comandante. En modo "Solo mi colección" solo cuentan los temas detectados, con más peso para las tribus que el comandante nombra. En ambos modos penaliza un poco las cartas de 6 o más de maná.
3. Llena primero las cuotas de wipes, remoción, ramp y robo, y completa con las cartas de mejor puntaje cuidando que no haya más de 6 cartas caras.
4. Agrega las tierras no básicas útiles (las que producen tus colores o que EDHREC recomienda) y completa con básicas en proporción a los símbolos de maná del deck.
5. Respeta el bracket: 0 Game Changers en brackets 1 y 2, hasta 3 en el bracket 3, sin límite en 4 y 5. Tampoco permite destrucción masiva de tierras hasta el bracket 3 ni turnos extra en los brackets 1 y 2.

### Roles de las cartas

Ramp, robo, remoción y wipes salen de las etiquetas de [Scryfall Tagger](https://tagger.scryfall.com), que mantiene la comunidad: `otag:ramp`, `otag:draw`, `otag:removal` y `otag:board-wipe`. El script muestra cuántas cartas trae cada una. Las cartas de los últimos 120 días que todavía no tienen etiquetas, y cualquier rol cuya descarga falle, se detectan con expresiones regulares sobre el texto oracle (`R_RAMP`, `R_DRAW`, `R_REMOVAL` y `R_WIPE` en el script). La página muestra cuál de las dos fuentes usó tu JSON.

## Qué puedes hacer en la página

- **Ajustar cuotas y bracket.** Cada comandante muestra el bracket más alto que alcanza con tus cartas y si te faltan tierras básicas.
- **Fijar cartas (☆).** Una carta fijada entra siempre y el deck se arma alrededor. También puedes fijar cualquier carta de tu colección desde el buscador "Fijar una carta".
- **Ver reemplazos (⇄).** Muestra 3 alternativas de tu colección con el mismo rol y una curva parecida. "Usar" cambia una por otra.
- **Quitar cartas (×).** Se reemplazan solas y quedan excluidas para ese comandante. Las devuelves desde "Excluidas".
- **Cuotas sin cumplir.** Si falta ramp, robo, remoción o wipes, explica por qué y sugiere qué comprar según EDHREC, con precio.
- **Parejas de comandantes.** Partner, Partner with, Friends forever, Choose a Background y Doctor's companion aparecen en el ranking como "Pareja", con la identidad de color combinada.
- **Mis decks.** Guarda decks con nombre, ábrelos después con sus ajustes, fijadas y excluidas, y ve qué cambió desde que los guardaste. Con "Descontar las cartas que ya están en mis otros decks guardados", un deck nuevo no usa cartas ni básicas que ya estén en otro.
- **Combos.** Muestra los combos de [Commander Spellbook](https://commanderspellbook.com) que ya están en el deck, los que puedes armar con tu colección ("Agregar al deck" fija sus piezas) y los que están a una carta, con su precio. En los brackets 1 y 2 no arma combos infinitos de 2 cartas, como piden las reglas.
- **Básicas de sobra.** Si tu colección casi no trae tierras básicas (menos de 20), asume que tienes de sobra. Lo puedes cambiar en los ajustes.
- **Copiar la lista** en el formato de Moxfield, Archidekt (con categorías y el comandante marcado), Arena / MTGO (secciones Commander y Deck) o texto por categorías.
- **Exportar e importar decks guardados.** "Copiar todos (JSON)" copia tus decks guardados; "Importar" los recupera en otro navegador o equipo.

Los decks guardados, las fijadas y las excluidas quedan en el navegador (localStorage). Para pasarlos a otro navegador, usa "Copiar todos (JSON)" e "Importar".

## Pruebas

`make test` corre dos grupos de pruebas, sin red. Conviene correrlo antes de cada commit.

- **`tests/test_pipeline.py`** (Python): lectura de los 8 formatos de colección, nombres en otros idiomas, roles con Tagger, parejas, combos en bloques y el script completo de punta a punta con los datos simulados de `tests/fixtures_simulados.py`.
- **`tests/test_motor.js`** (Node): reglas que todo deck debe cumplir (100 cartas, singleton, identidad de color, cartas propias, brackets, combos de 2 cartas, fijas, excluidas, reservas, básicas) en colecciones sintéticas variadas de `tests/colecciones.js`: un color, cinco colores, sin básicas, pocas cartas y con parejas. Incluye una prueba de rendimiento con 3.000 cartas.

## Rendimiento

El ranking aparece de inmediato. Las etiquetas que exigen armar un deck por comandante (bracket máximo y básicas faltantes) se calculan después, en bloques, sin congelar la página. Como referencia: con 650 cartas todo está listo en menos de un segundo; con 10.000 cartas y 700 comandantes, en unos 5 segundos.

## Pendiente

Ver [ROADMAP.md](ROADMAP.md).
