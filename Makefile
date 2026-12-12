# Magic Wizard: atajos para no recordar los comandos.
#   make datos COLECCION=data/MiColeccion.csv   genera datos_mtg.json
#   make app                                    abre el constructor en el navegador
#   make test                                   corre todas las pruebas (sin red)

PY ?= python3
COLECCION ?= $(wildcard data/*.csv data/*.txt)
EXCLUIR ?= $(wildcard decks/*.txt decks/*.csv)

.PHONY: datos app test test-py test-js

datos:
	$(PY) mtg_pipeline.py --coleccion $(COLECCION) $(if $(EXCLUIR),--excluir $(EXCLUIR))

app:
	open constructor.html

test: test-py test-js

test-py:
	$(PY) -m unittest discover -s tests -p "test_*.py"

test-js:
	@command -v node >/dev/null || { echo "Falta Node.js para las pruebas del motor: brew install node"; exit 1; }
	node --test tests/test_motor.js
