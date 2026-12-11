# Magic Wizard

Genera decks de Commander a partir de tu colección de Magic en Moxfield.

Son dos piezas:

1. **`mtg_pipeline.py`**: lee el CSV de tu colección, lo cruza con Scryfall (identidad de color, legalidad, tipo, texto) y con EDHREC (qué cartas juega la comunidad con cada comandante) y genera `datos_mtg.json`.
2. **`constructor.html`**: página que carga ese JSON, rankea los comandantes que mejor aprovechan tu colección y arma el deck con cuotas ajustables. Funciona sin servidor: ábrela en el navegador o úsala como artifact en Claude.

## Uso

Solo necesitas Python 3.9 o superior, sin librerías extra.

```bash
# 1. Exporta tu colección en Moxfield: Collection → More → Export → CSV
# 2. Corre el pipeline
python3 mtg_pipeline.py --coleccion data/Coleccion.csv

# Si tienes decks armados que no quieres desarmar, pásale sus listas
# (en Moxfield: More → Export → Plain Text, guárdalas como .txt)
python3 mtg_pipeline.py --coleccion data/Coleccion.csv --excluir decks/*.txt

# 3. Abre constructor.html y arrastra datos_mtg.json
open constructor.html
```

La primera vez descarga el bulk de Scryfall (unos 150 MB), las etiquetas de roles de Scryfall Tagger y consulta EDHREC para cada comandante posible de tu colección, así que tarda unos minutos. Todo queda en `cache_mtg/`: Scryfall y Tagger se renuevan cada 7 días y EDHREC cada 14.

### Opciones del script

| Opción | Qué hace |
|---|---|
| `--coleccion` | CSV exportado de Moxfield (obligatorio) |
| `--excluir` | Decklists en texto plano cuyas cartas no están disponibles |
| `--salida` | Nombre del JSON de salida (por defecto `datos_mtg.json`) |
| `--cache` | Carpeta de caché (por defecto `cache_mtg`) |
| `--max-comandantes` | Límite de comandantes a consultar en EDHREC (por defecto 250) |
| `--sin-red` | No descarga nada, usa solo la caché |
| `--scryfall-archivo` | Usa un `oracle-cards.json` que ya tengas |
| `--sin-tagger` | No usa Scryfall Tagger: detecta los roles solo por el texto de las cartas |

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

Ramp, robo, remoción y wipes salen de las etiquetas de [Scryfall Tagger](https://tagger.scryfall.com), que mantiene la comunidad (`otag:ramp`, `otag:draw`, `otag:removal`, `otag:sweeper` y variantes). Las cartas de los últimos 120 días que todavía no tienen etiquetas, y cualquier rol cuya descarga falle, se detectan con expresiones regulares sobre el texto oracle (`R_RAMP`, `R_DRAW`, `R_REMOVAL` y `R_WIPE` en el script). La página muestra cuál de las dos fuentes usó tu JSON.

## Qué puedes hacer en la página

- **Ajustar cuotas y bracket.** Cada comandante muestra el bracket más alto que alcanza con tus cartas y si te faltan tierras básicas.
- **Fijar cartas (☆).** Una carta fijada entra siempre y el deck se arma alrededor. También puedes fijar cualquier carta de tu colección desde el buscador "Fijar una carta".
- **Ver reemplazos (⇄).** Muestra 3 alternativas de tu colección con el mismo rol y una curva parecida. "Usar" cambia una por otra.
- **Quitar cartas (×).** Se reemplazan solas y quedan excluidas para ese comandante. Las devuelves desde "Excluidas".
- **Cuotas sin cumplir.** Si falta ramp, robo, remoción o wipes, explica por qué y sugiere qué comprar según EDHREC, con precio.
- **Parejas de comandantes.** Partner, Partner with, Friends forever, Choose a Background y Doctor's companion aparecen en el ranking como "Pareja", con la identidad de color combinada.
- **Mis decks.** Guarda decks con nombre, ábrelos después con sus ajustes, fijadas y excluidas, y ve qué cambió desde que los guardaste. Con "Descontar las cartas que ya están en mis otros decks guardados", un deck nuevo no usa cartas ni básicas que ya estén en otro.
- **Copiar para Moxfield.** El comandante (o los dos) va en las primeras líneas: al importar, márcalo como comandante si Moxfield no lo detecta.

Los decks guardados, las fijadas y las excluidas quedan en el navegador (localStorage). Si abres la página en otro navegador o borras sus datos, no aparecen.

## Pendiente

Ver [ROADMAP.md](ROADMAP.md).
