.PHONY: verify test templates clean

PYTHON ?= python3
CLI := $(PYTHON) bin/blood-factory
TEMPLATES := policy-cage binary-validator cdylib-worker sidecar-cli

templates:
	$(CLI) templates

test:
	$(PYTHON) -m unittest discover -s tests -v

verify: test
	@set -e; for tpl in $(TEMPLATES); do \
		$(CLI) verify "templates/$$tpl"; \
	done

clean:
	@for tpl in $(TEMPLATES); do \
		rm -rf "templates/$$tpl/dist" "templates/$$tpl/.blood"; \
	done
	find . -type d -name __pycache__ -exec rm -rf {} +
