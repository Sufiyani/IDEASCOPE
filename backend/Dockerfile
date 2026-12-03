FROM python:3.12-slim

# Proposal generation (Feature 4) needs:
# - Java + PlantUML: renders the diagrams Claude writes as PlantUML code (offline)
# - LibreOffice Writer (no GUI): converts the generated DOCX proposal to PDF
# - Liberation fonts (metric-compatible with Times New Roman) and DejaVu (symbols like ☑)
ARG PLANTUML_VERSION=1.2024.7
ARG PLANTUML_SHA256=e34c12bbe9944f1f338ca3d88c9b116b86300cc8e90b35c4086b825b5ae96d24
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        default-jre-headless libreoffice-writer-nogui fonts-liberation fonts-dejavu-core \
        curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/plantuml \
    && curl -fsSL -o /opt/plantuml/plantuml.jar \
        "https://github.com/plantuml/plantuml/releases/download/v${PLANTUML_VERSION}/plantuml-${PLANTUML_VERSION}.jar" \
    && echo "${PLANTUML_SHA256}  /opt/plantuml/plantuml.jar" | sha256sum -c -
ENV PLANTUML_JAR=/opt/plantuml/plantuml.jar

WORKDIR /code

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
