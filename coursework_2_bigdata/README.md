# Курсовая работа № 2 — сравнение технологий обработки больших текстовых данных

## Цель исследования

Сравнить три подхода к обработке одного англоязычного текстового корпуса:

1. **Python** — последовательная обработка.
2. **Hadoop MapReduce** — обработка через несколько Mapper и один Reducer.
3. **Apache Spark** — распределённая обработка через RDD.

Все платформы выполняют частотный анализ слов, Unigram/Bigram/Trigram и словарную оценку стилевых маркеров. Python служит эталоном корректности.

## Структура

- `common/text_analysis.py` — эталонная токенизация и анализ Python.
- `common/style_lexicons.json` — общие словари стилевых маркеров.
- `common/shard_text.py` — потоковая подготовка шардов с правым контекстом.
- `hadoop/` — Hadoop Streaming mapper, reducer и launcher.
- `spark/` — полный анализ PySpark и launcher.
- `python/analyze.py` — последовательный эталон.

## Подготовка стенда

Из каталога `coursework_2_bigdata`:

```powershell
docker compose up -d --build
docker compose ps
```

Spark UI: http://localhost:8080  
Hadoop NameNode UI: http://localhost:9870

Docker Compose запускает все компоненты на одной машине. Это одноузловой учебный стенд, а не многомашинный кластер.

## Python baseline

```powershell
docker compose exec benchmark python python/analyze.py data/agriculture_1mb.txt --output results/python_agriculture_1mb.json
```

## Hadoop: несколько Mapper, один Reducer

Подготовщик разбивает последовательность токенов на шарды. Каждый шард содержит принадлежащие ему токены и небольшой правый контекст. Mapper считает только принадлежащие шарду токены, но использует контекст для n-грамм и фраз, начинающихся в его собственной части.

```powershell
docker compose exec namenode bash /workspace/hadoop/run_analysis.sh /workspace/data/agriculture_1mb.txt /workspace/results/hadoop_agriculture_1mb.json
```

Размер части по умолчанию — 500 000 токенов. Для теста с меньшими шардами:

```powershell
docker compose exec -e SHARD_TOKENS=50000 namenode bash /workspace/hadoop/run_analysis.sh /workspace/data/agriculture_10mb.txt /workspace/results/hadoop_agriculture_10mb.json
```

Runner измеряет подготовку шардов, загрузку в HDFS и время Hadoop job отдельно. Hadoop job включает запуск задач, shuffle и Reducer; старт контейнеров не включён.

## Spark: полный анализ

Spark запускается в контейнере `spark-worker`, где уже установлены Java и Spark 3.5.1. Контейнер имеет доступ на запись к `/workspace`, чтобы сохранять шарды и JSON-результаты.

```powershell
docker compose exec spark-worker bash /workspace/spark/run_analysis.sh /workspace/data/agriculture_1mb.txt /workspace/results/spark_agriculture_1mb.json
```

Настройки: `SHARD_TOKENS`, `MIN_PARTITIONS`, `TOP_K`. По умолчанию размер шарда — 500 000 токенов, минимум партиций — 4. Число фактически запущенных задач следует проверять в Spark UI и фиксировать в протоколе измерений.

## Проверка эквивалентности

```powershell
python -c "import json; a=json.load(open('coursework_2_bigdata/results/python_agriculture_1mb.json',encoding='utf-8')); b=json.load(open('coursework_2_bigdata/results/spark_agriculture_1mb.json',encoding='utf-8')); keys=['token_count','unique_words','word_frequencies','ngrams','style']; [print(k, 'MATCH' if a.get(k)==b.get(k) else 'DIFFER') for k in keys]"
```

Для Hadoop замените имя выходного файла на `hadoop_agriculture_1mb.json`. Реализацию нельзя считать проверенной до совпадения всех пяти полей с Python.

## Методика

- Использовать одинаковый входной файл, словари, top-K и токенизацию.
- Выполнять не менее пяти повторов каждой конфигурации после прогрева.
- Фиксировать версии ПО, CPU, RAM, ОС, объём файла, число токенов, размер шардов и фактическое число задач.
- Разделять подготовку данных, загрузку в HDFS и вычисления.
- Для Spark отдельно указывать подготовку шардов и время Spark job.
- Публиковать медиану и разброс повторов, а не только лучший результат.
- Не сравнивать времена с разными границами измерения как прямое ускорение.

## Ограничения

Стилевые словари — экспериментальный baseline, а не валидированный универсальный классификатор.

Если тестовые файлы сформированы как вложенные префиксы одного исходного файла, это не независимые выборки. В таком случае выводы следует формулировать как сравнение обработки возрастающих объёмов одного корпуса. Не описывай корпус как исключительно аграрный, если в исходнике присутствуют тексты других тематик.

До прохождения тестов эквивалентности и повторных измерений результаты параллельных реализаций нельзя считать подтверждёнными.
