"""Локальный поиск по вопросам, ответам и текстам памяток. Python 3.9+."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def words(value):
    return re.findall(r"[a-zа-я0-9]+", value.casefold().replace("ё", "е"))


def roots(text):
    def stem(word):
        for root in ("смет", "окн", "фонд", "дом", "рам", "стеклопакет", "стар"):
            if word.startswith(root):
                return root
        return word[:5]
    return {stem(word) for word in words(text)
            if len(word) > 2 and word not in {"для", "при", "как", "что", "или", "где", "это"}}


def pairs(text):
    # Например, «старый фонд» точнее описывает задачу, чем «старые рамы».
    tokens = [token for w in words(text) for token in roots(w)]
    return set(zip(tokens, tokens[1:]))


def search(query, limit=4):
    catalog = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))
    result = []
    wanted = roots(query)
    phrases = pairs(query)
    titles = Counter(word for t in catalog["topics"] for src in t["sources"]
                     for word in roots(src["title"]))
    for t in catalog["topics"]:
        text = (ROOT / t["guide"]).read_text(encoding="utf-8")
        cases = ([t["example"]] if t["example"] else []) + t["other_examples"]
        fields = [(8, t["title"] + " " + t["question"]), (4, t["summary"]),
                  (3, " ".join(x["summary"] for x in cases)), (1, text)]
        best = max(t["sources"], key=lambda s: (len(phrases & pairs(s["title"])), len(wanted & roots(s["title"]))))
        # Редкое название материала полезнее частого слова «окна».
        score = sum(5 + 18 / titles[word] for word in wanted & roots(best["title"]))
        score += sum(weight * len(wanted & roots(value)) for weight, value in fields)
        score += 16 * len(phrases & (pairs(t["title"]) | pairs(t["question"])))
        score += 22 * len(phrases & pairs(best["title"]))
        if query.strip().casefold() == t["id"]:
            score += 1000
        if wanted and " ".join(words(query)) in " ".join(words(text)):
            score += 5
        if score:
            ordered = [best] + [s for s in t["sources"] if s != best]
            result.append((score, dict(t, sources=ordered)))
    result.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    return [t for _, t in result[:limit]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="Вопрос или ID темы")
    parser.add_argument("--json", action="store_true", help="Вывести машинно-читаемый список")
    parser.add_argument("--limit", type=int, default=4, help="От 1 до 16 результатов")
    args = parser.parse_args()
    if not 1 <= args.limit <= 16:
        parser.error("Укажите от 1 до 16 результатов")
    items = search(args.query, args.limit)
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return
    if not items:
        print("Совпадений нет. Попробуйте указать предмет вопроса одним словом.")
    for t in items:
        print(t["title"], "·", t["guide"])
        print(t["summary"])
        print("Анкета —", t["template"])
        top = t["sources"][0]
        print("Источник —", top["title"], top["url"])
        cases = ([t["example"]] if t["example"] else []) + t["other_examples"]
        for example in cases:
            if roots(args.query) & roots(example["title"] + " " + example["summary"]):
                print("Объект по теме —", example["title"], example["url"])
                break
        print()


if __name__ == "__main__":
    main()
