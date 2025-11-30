FROM blender:latest

WORKDIR /app

COPY pyproject.toml poetry.lock ./

COPY src/blender/convert.py /convert.py
CMD ["blender", "-b", "-P", "/convert.py"]

RUN pip install poetry

RUN poetry config virtualenvs.create false  \
    && poetry lock \
    && poetry install

ADD . .

FROM blender:latest

WORKDIR /app
COPY pyproject.toml poetry.lock ./
RUN apt update && apt install -y python3-pip python3-venv
RUN pip install poetry

RUN poetry config virtualenvs.create false  \
    && poetry lock \
    && poetry install

COPY src/api api
COPY src/worker worker
COPY src/blender blender

CMD bash -c "\
    uvicorn api.api:app --host 0.0.0.0 --port 9000 & \
    python3 /app/worker/worker.py \
"