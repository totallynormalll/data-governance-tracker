"""Сборка пояснительной записки в формате .docx."""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import content1
import content2
import content3
import content4
from docx_helpers import ReportBuilder

OUTPUT = os.path.join(BASE, "Пояснительная_записка_Data_Owner_Data_Steward.docx")


def render(builder, blocks):
    for block in blocks:
        kind = block[0]
        payload = block[1] if len(block) > 1 else None

        if kind == "h1":
            builder.h1(payload)
        elif kind == "h2":
            builder.h2(payload)
        elif kind == "p":
            builder.p(payload)
        elif kind == "ref":
            builder.ref(payload)
        elif kind == "bullets":
            builder.bullets(payload)
        elif kind == "numbers":
            builder.numbers(payload)
        elif kind == "table":
            builder.table(**payload)
        elif kind == "figure":
            builder.figure(**payload)
        elif kind == "code":
            builder.code(payload)
        elif kind == "code_file":
            builder.code_file(**payload)
        else:
            raise ValueError(f"Неизвестный тип блока: {kind}")


def main():
    os.chdir(BASE)
    builder = ReportBuilder(OUTPUT)
    builder.title_page()
    builder.toc()

    for module in (content1, content2, content3, content4):
        render(builder, module.BLOCKS)

    builder.save()
    size_kb = os.path.getsize(OUTPUT) / 1024
    print(f"Документ сохранён: {OUTPUT}")
    print(f"Таблиц: {builder.table_no}, рисунков: {builder.figure_no}, размер: {size_kb:.0f} КБ")


if __name__ == "__main__":
    main()
