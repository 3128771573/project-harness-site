"""Rebuild the practice bank. Usage: python ops/import-marx-bank.py INPUT.docx OUTPUT.json."""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
TYPES = {'单选': 'single', '多选': 'multiple', '判断': 'judge'}
CHAPTERS = ['导论', '唯物论与辩证法', '认识论', '唯物史观', '资本主义的本质', '资本主义的发展', '科学社会主义', '共产主义']
RANGES = [(21, 0), (109, 1), (130, 2), (135, 1), (192, 2), (266, 3),
          (324, 4), (329, 5), (331, 4), (333, 5), (346, 4), (354, 5),
          (358, 4), (386, 5), (393, 6), (418, 7), (419, 6), (433, 7)]
# Mixed homework blocks contain questions from other chapters.
OVERRIDES = {9: 3, 15: 6, 27: 2, 28: 2, 29: 2, **dict.fromkeys(range(34, 39), 0),
             40: 0, 41: 0, 42: 0, **dict.fromkeys(range(48, 58), 0), 58: 3,
             104: 2, 105: 0, 176: 1, 180: 3, 304: 4, 313: 5, 314: 5,
             360: 4, 393: 0, 417: 6, 418: 6, 427: 6, 428: 5, 430: 5, 433: 6}
EXPLAIN = {
    '002': '这道单选题的选项里，课程选 C。立场、观点、方法是学习要掌握的内容，和 055 考查的理论联系实际不冲突。',
    '055': '这道判断题考查学习时如何运用理论。课程判「对」，注意和 002 的选项语境区分。',
    '080': '本题四个选项在问事物是否相互联系，考的是联系的普遍性。',
    '090': '本题四个选项在问联系是哪一种。城门与鱼通过取水这一中间环节发生联系，所以选间接联系。',
    '288': '剩余劳动时间为 6−2＝4 小时。剩余价值率是剩余劳动时间除以必要劳动时间，4÷2＝2，即 200%。',
    '301': '增值额为 120−100＝20 万元，可变资本是用来雇工的 10 万元。剩余价值率为 20÷10＝2，即 200%。',
    '302': '平均利润＝预付资本×平均利润率。若以题目所给 15＋5 万元为计算基数，平均利润为 2 万元，生产价格为 22 万元。',
}
NOTES = {'301': '「40用来」按课程原文保留。结合前后数字，计算时单位为万元。'}
OPTION_CORRECTIONS = {
    ('279', 'B'): ('劳动力商品的使用价值是价值和剩余价值和源泉', '劳动力商品的使用价值是价值和剩余价值的源泉'),
}


def text(element):
    return ''.join((n.text or '') if n.tag == W+'t' else '\n' if n.tag == W+'br'
                   else ' ' if n.tag == W+'tab' else '' for n in element.iter()).strip()


def rows(table):
    return [[text(cell) for cell in row.findall(W+'tc')] for row in table.findall(W+'tr')]


def chapter(number):
    return OVERRIDES.get(number, next(value for end, value in RANGES if number <= end))


def load(source):
    with ZipFile(source) as archive:
        body = ET.fromstring(archive.read('word/document.xml')).find(W+'body')
    frequency_rows, answer_rows = map(rows, body.findall(W+'tbl'))
    repeats = {row[0]: list(map(int, re.findall(r'\d+', row[1]))) for row in frequency_rows[1:]}
    pairs = [(key, answer) for row in answer_rows[1:] for key, answer in zip(row[::2], row[1::2]) if key]
    appendix = dict(pairs)
    assert len(pairs) == len(appendix) == 433 and len(repeats) == 59
    questions, lesson_totals = [], []
    current, starred = None, False
    for element in body.findall(W+'p'):
        line = text(element)
        lesson = re.fullmatch(r'第.+次课\s*(\d+)\s*题', line)
        if lesson:
            lesson_totals.append(int(lesson[1]))
            continue
        if line.startswith('附录A'):
            break
        header = re.fullmatch(r'(\d{3})(★?)\s*【(单选|多选|判断)\s*·\s*[\d.]+分】(.+)', line, re.S)
        if header:
            qid, starred, kind, stem = header.groups()
            annotation = re.search(r'（另见第([\d、]+)次课）$', stem)
            listed = [len(lesson_totals)] + ([int(n) for n in annotation[1].split('、')] if annotation else [])
            assert bool(starred) == (qid in repeats) and listed == repeats.get(qid, listed), (qid, listed)
            current = {'id': qid, 'type': TYPES[kind], 'stem': (stem[:annotation.start()] if annotation else stem).strip(),
                       'chapter': chapter(int(qid)), 'homework': listed, 'options': {}}
            questions.append(current)
            continue
        if not line or current is None:
            continue
        option = re.fullmatch(r'([A-Z])[.．、]\s*(.+)', line, re.S)
        if option:
            key, value = option[1], option[2].strip()
            assert key not in current['options'] and 'answer' not in current
            correction = OPTION_CORRECTIONS.get((current['id'], key))
            if correction:
                assert value == correction[0], (current['id'], key, value)
                value = correction[1]
            current['options'][key] = value
            continue
        assert line.startswith('答案：') and 'answer' not in current, (current['id'], line)
        qid = current['id']
        original = line[3:].strip()
        assert appendix[qid] == original, (qid, original, appendix[qid])
        current['answer'] = list({'对': 'A', '错': 'B'}.get(original, original))
        if qid in EXPLAIN:
            current['explanation'] = EXPLAIN[qid]
        if qid in NOTES:
            current['note'] = NOTES[qid]
    assert [q['id'] for q in questions] == [f'{i:03d}' for i in range(1, 434)]
    assert Counter(q['type'] for q in questions) == {'single': 315, 'multiple': 62, 'judge': 56}
    assert len(lesson_totals) == 12 and Counter(q['homework'][0] for q in questions) == dict(enumerate(lesson_totals, 1))
    assert sum(len(q['homework']) for q in questions) == 496
    for q in questions:
        assert ''.join(q['options']) == ('AB' if q['type'] == 'judge' else 'ABCD'), q['id']
        answer = q['answer']
        assert len(answer) == len(set(answer)) and set(answer) <= q['options'].keys(), q['id']
        assert (2 <= len(answer) <= 4) if q['type'] == 'multiple' else len(answer) == 1
    return {'schema': 1, 'sourceSha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'chapters': CHAPTERS, 'questions': questions}


if __name__ == '__main__':
    source, output = map(Path, sys.argv[1:])
    bank = load(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(bank, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('433 valid questions, 496 homework occurrences, 433 appendix matches')
