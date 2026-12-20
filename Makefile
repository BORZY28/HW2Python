.PHONY: install task-a task-b task-all api cli
install:
	pip install -e .
task-a:
	python -m hw2_analysis a
task-b:
	python -m hw2_analysis b
task-all:
	python -m hw2_analysis all
api:
	docker compose up --build
cli:
	python client/cli.py
