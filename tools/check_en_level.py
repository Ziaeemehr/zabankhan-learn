#!/usr/bin/env python3
"""Validate English A2 or B1 draft bundles, including legacy A2 lessons."""
from collections import Counter
from copy import deepcopy
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from check_en_pilot import check_options, check_question, check_text, require

ROOT = Path(__file__).resolve().parents[1]

def load(bundle):
    index = json.loads((bundle / 'index.json').read_text(encoding='utf-8'))
    lessons = []
    for unit in index['units']:
        lessons += json.loads((bundle / unit['file']).read_text(encoding='utf-8'))['lessons']
    return index['units'], lessons

def main():
    if len(sys.argv) != 3 or sys.argv[2] not in ('A2', 'B1'):
        raise ValueError('usage: python3 tools/check_en_level.py BUNDLE A2|B1')
    bundle, level = Path(sys.argv[1]), sys.argv[2]
    units, lessons = load(bundle)
    notes = {n['id'] for n in json.loads((ROOT / 'drafts/en/grammar/notes.json').read_text(encoding='utf-8'))['notes']}
    check_text({'units': units, 'lessons': lessons}, 'bundle')
    require(bool(units) and len(lessons) == 2 * len(units), f'expected two lessons per {level} unit')
    known, ids, turn_count = set(), [], 0
    for unit in units:
        require(unit['level'] == level and len(unit['reviewQuestions']) == 1 and len(unit['assessmentQuestions']) == 1, unit['id'])
        for key in ('reviewQuestions', 'assessmentQuestions'):
            for q in unit[key]: check_question(q, ids)
        ids.append(unit['id'])
    for unit in units:
        ul = [l for l in lessons if l['unitId'] == unit['id']]
        require([l['order'] for l in ul] == [1, 2], f"{unit['id']}: need 2 lessons ordered 1,2")
        for lesson in ul:
            lid = lesson['id']; ids.append(lid)
            require(lid.startswith(f'en.{level.lower()}.') and lesson['level'] == level and lesson['status'] == 'draft', lid)
            legacy = level == 'A2' and unit['order'] <= 10
            trange, vrange = ((6, 8), (4, 5)) if legacy else ((12, 16), (6, 8))
            require(trange[0] <= len(lesson['turns']) <= trange[1] and vrange[0] <= len(lesson['vocabulary']) <= vrange[1], f'{lid}: turns/vocab count')
            core_questions = [q for q in lesson['questions'] if q.get('skill') != 'grammar']
            qrange = (4, 4) if legacy else (5, 6)
            require(qrange[0] <= len(core_questions) <= qrange[1], f'{lid}: dialogue question count')
            require(set(lesson['grammarNoteIds']) <= notes, f'{lid}: unknown grammar note')
            require({t['noteId'] for t in lesson['grammarTips']} <= set(lesson['grammarNoteIds']), f'{lid}: tip note id')
            turns = {t['id']: t for t in lesson['turns']}; require(len(turns) == len(lesson['turns']), f'{lid}: duplicate turn id')
            turn_count += len(turns); text = ' '.join(t['french'] for t in lesson['turns']); lines = {f"{t['speaker']}: {t['french']}" for t in lesson['turns']}; kinds=[]
            for q in lesson['questions']:
                checked = q
                if 'exercise' in q and '___' in q['exercise']['stimulus']:
                    checked = deepcopy(q)
                    ex = checked['exercise']
                    ex['stimulus'] = ex['stimulus'].replace('___', ex['options'][ex['acceptedOptionIds'][0]])
                check_question(checked, ids)
                if q.get('skill') == 'grammar':
                    continue
                if 'reorder' in q:
                    kinds.append('reorder'); require(q['reorder']['sentence'] in text, f"{q['id']}: reorder sentence not in turns"); continue
                ex=q['exercise']; st=ex['stimulus']
                if '___' in st:
                    kinds.append('fill'); line=st.replace('___', ex['options'][ex['acceptedOptionIds'][0]])
                    require(any(line in t['french'] for t in lesson['turns']), f"{q['id']}: completed line not in turns")
                else:
                    kinds.append('choice')
                    for s in st.split('\n'): require(s in lines, f"{q['id']}: stimulus line not a turn: {s}")
            require('choice' in kinds and 'reorder' in kinds, f'{lid}: need choice and reorder questions')
            for r in lesson['study']['reviewOf']: require(r in known, f'{lid}: reviewOf target missing or not earlier in pack: {r}')
            L=lesson['study']['listening']; check_options(L['options'], f'{lid}.listening')
            require(L['correctOptionId'] in L['options'] and L['turnIds'] and set(L['turnIds']) <= set(turns), f'{lid}: listening')
            known.add(lid)
    dup=[i for i,c in Counter(ids).items() if c>1]; require(not dup, f'duplicate ids {dup}')
    print(f'OK English {level} draft: {len(units)} units, {len(lessons)} lessons, {len(ids)} ids, {turn_count} turns')
if __name__ == '__main__':
    try: main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e: sys.exit(f'INVALID English level draft: {e}')
