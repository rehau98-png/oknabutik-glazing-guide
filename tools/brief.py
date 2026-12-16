"""Локальная подготовка запроса на расчёт. Python 3.9+, без внешних библиотек."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "house": [
        "Режим проживания, материал стен и стадия строительства",
        "Ведомость проёмов в мм, количество и варианты открывания",
        "Ширина свободного прохода и направление сдвига портала",
        "Уровни пола и террасы, требования к порогу",
        "Цвет снаружи и внутри, условия доставки крупного стекла",
    ],
    "balcony": [
        "Тип дома, этаж и наличие перекрытия сверху",
        "Стороны балкона и размеры в мм",
        "Существующие рамы и ограждение",
        "Сезонность, желаемые створки и расположение мебели",
        "Нужны ли крыша, утепление, отделка и демонтаж",
    ],
    "loggia": [
        "Тип дома, этаж и назначение лоджии",
        "Ширина и высота в мм, число секций, заполнение нижнего ряда",
        "Существующие стойки, ригели, цвет снаружи и требования к фасаду",
        "Схема открывания при взгляде из помещения",
        "Примыкания, утепление, отделка и вентиляция",
    ],
}
CHECK = {
    "house": "Покажите на эскизе ширину прохода, узел порога и водоотвод. Уточните, потребуется ли спецтехника.",
    "balcony": "Укажите, кто оценит допустимую нагрузку, состояние ограждения и необходимость отдельной крыши.",
    "loggia": "Покажите фасад до и после замены, оставляемые элементы, защиту примыканий и решение по дренажу.",
}


def build(key, answers):
    prompts = ["Регион без точного адреса", *FIELDS[key]]
    if len(answers) != len(prompts):
        raise ValueError("Количество ответов не совпадает с количеством вопросов")
    catalog = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))
    topic = next(t for t in catalog["topics"] if t["id"] == key)
    rows = [f"# {topic['title']}", "", "Прошу подготовить предварительный расчёт.", ""]
    for label, answer in zip(prompts, answers):
        value = " ".join(answer.split()) or "уточнить при замере"
        rows.append(f"- {label} — {value}")
    rows += ["", CHECK[key], "",
             "Укажите состав изделий и стеклопакетов. Выделите подготовку, доставку, "
             "подъём, монтаж, отделку и вывоз. Отметьте исключения, допущения "
             "и позиции, цену которых можно назвать только после осмотра."]
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=FIELDS)
    parser.add_argument("--blank", action="store_true", help="Вывести подробную пустую анкету")
    args = parser.parse_args()
    if args.blank:
        print((ROOT / "templates" / (args.scenario + ".md")).read_text(encoding="utf-8"), end="")
        return
    print("Оставьте неизвестные поля пустыми. Не вводите личные данные.", file=sys.stderr)
    answers = []
    for label in ["Регион без точного адреса", *FIELDS[args.scenario]]:
        print(label + " > ", file=sys.stderr, end="", flush=True)
        try:
            answers.append(input())
        except EOFError:
            parser.error("Нужны ответы на все вопросы. Для пустой анкеты укажите --blank.")
    print(build(args.scenario, answers))


if __name__ == "__main__":
    main()
