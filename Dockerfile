FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY tollcheck ./tollcheck
RUN pip install --no-cache-dir ".[azure]"
RUN useradd --create-home runner
USER runner
ENTRYPOINT ["tollcheck"]
