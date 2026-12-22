# Курсовая работа № 2 — сравнение технологий Big Data

## Цель

Сравнить время выполнения одной задачи обработки текста (Word Count) для файлов разных размеров с использованием:

1. **Python** — последовательная обработка на одном процессе.
2. **Hadoop MapReduce** — Hadoop Streaming с Python mapper/reducer.
3. **Apache Spark** — PySpark.

Все реализации используют одинаковую токенизацию: последовательности букв, цифр и символов подчёркивания; регистр не учитывается.

## Структура

```text
coursework_2_bigdata/
├── docker-compose.yml
├── requirements.txt
├── data/generate.py
├── python/wordcount.py
├── hadoop/mapper.py
├── hadoop/reducer.py
├── hadoop/run.sh
├── spark/wordcount.py
└── results/
```

## Запуск среды

Из каталога `coursework_2_bigdata`:

```bash
docker compose up -d
```

Веб-интерфейсы:
- Hadoop NameNode: http://localhost:9870
- Spark Master: http://localhost:8080

Сгенерировать входные файлы размером 1, 10 и 100 MiB:

```bash
docker compose exec benchmark python data/generate.py
```

Или задать размеры явно:

```bash
docker compose exec benchmark python data/generate.py --megabytes 1 5 20 100
```

## Запуск Word Count

**Python:**

```bash
docker compose exec benchmark python python/wordcount.py data/generated/text_1mb.txt
```

**Hadoop Streaming:**

```bash
docker compose exec namenode bash /workspace/hadoop/run.sh /workspace/data/generated/text_1mb.txt
```

**Spark:**

```bash
docker compose exec benchmark python spark/wordcount.py /workspace/data/generated/text_1mb.txt
```

Повторить команды для каждого размера файла. Результаты каждого запуска следует сохранять в `results/`.

## Методика эксперимента

- Для каждого размера выполнить каждый подход не менее 5 раз.
- Использовать один и тот же файл и одну задачу.
- Зафиксировать CPU, RAM, ОС и версии Docker-образов.
- Сначала запустить и дождаться готовности всех сервисов; время запуска контейнеров не включать в вычислительные замеры.
- Отдельно учитывать накладные расходы самих платформ: Hadoop Streaming включает загрузку файла в HDFS и запуск MapReduce-задачи; Spark измеряет выполнение распределённой задачи после создания SparkSession; Python измеряет чтение и подсчёт в одном процессе.
- Перед построением графиков проверить совпадение количества токенов и уникальных слов.

## Ограничения

Это одноузловой учебный стенд на одной машине, а не многонодовый кластер. Hadoop использует один reducer. Поэтому результаты характеризуют конкретную конфигурацию и выбранную задачу, а не универсальную производительность технологий.

## Следующие этапы

1. Проверить Compose на целевой ОС и устранить возможные несовместимости образов.
2. Добавить автоматический сценарий серии замеров и CSV-логирование.
3. Автоматически сверять результаты всех трёх реализаций.
4. Построить диаграммы и подготовить анализ для текста курсовой.
