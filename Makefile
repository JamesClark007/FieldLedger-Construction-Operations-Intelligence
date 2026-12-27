.PHONY: install run test clean

install:
	python -m pip install -r requirements.txt

run:
	uvicorn app.main:app --reload

test:
	pytest -q

clean:
	rm -rf .data .pytest_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
