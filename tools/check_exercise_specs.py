#!/usr/bin/env python3
"""Validate closed exercise specs in a lesson bundle directory."""
import json, pathlib, re, sys
PERSIAN=re.compile(r'[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]')
bundle=pathlib.Path(sys.argv[1]); errors=[]; total=0
for index in json.loads((bundle/'index.json').read_text(encoding='utf-8'))['units']:
 path=bundle/index.get('bundleFile',index['file'])
 data=json.loads(path.read_text(encoding='utf-8'))
 for lesson in data['lessons']:
  lid=lesson['id']; specs=lesson.get('exerciseSpecs',[]); ids=set(); turn_ids={t['id'] for t in lesson.get('turns',[])}
  if lesson.get('practiceMode')!='comprehension_plus_output': errors.append(f'{lid}: practiceMode missing or incorrect')
  if len(specs) not in (4,5): errors.append(f'{lid}: expected 4-5 exerciseSpecs, got {len(specs)}')
  for e in specs:
   total+=1; eid=e.get('id','<missing>')
   if eid in ids: errors.append(f'{lid}: duplicate exercise id {eid}')
   ids.add(eid)
   if not eid.startswith(lid+'.'): errors.append(f'{eid}: id must be unique and lesson-scoped')
   if e.get('type') not in {'choice','multiple_choice','meaning_choice','fill_blank'}: errors.append(f'{eid}: unsupported type {e.get("type")}')
   if e.get('skill') not in {'reading','listening','vocabulary','inference','grammar'}: errors.append(f'{eid}: invalid skill')
   missing=set(e.get('sourceTurnIds',[]))-turn_ids
   if not e.get('sourceTurnIds') or missing: errors.append(f'{eid}: sourceTurnIds missing or unknown {sorted(missing)}')
   options=e.get('options',[]); answers=e.get('acceptedAnswers',[])
   if not 3<=len(options)<=4: errors.append(f'{eid}: expected 3-4 options')
   if any(PERSIAN.search(str(o)) for o in options): errors.append(f'{eid}: option text must be English only')
   if not answers or any(a not in options for a in answers): errors.append(f'{eid}: acceptedAnswers must be option text exactly')
   if len(options)!=len(set(options)): errors.append(f'{eid}: options must be unique')
   if sum(1 for o in options if o in answers)!=1: errors.append(f'{eid}: expected exactly one matching correct option')
   if not e.get('feedback','').strip(): errors.append(f'{eid}: feedback missing')
  if not {'inference','vocabulary','grammar'}.issubset({e.get('skill') for e in specs}): errors.append(f'{lid}: missing required skill mix')
print('\n'.join(errors) if errors else f'OK {total} exercise specs across {len(json.loads((bundle/"index.json").read_text(encoding="utf-8"))["units"])} units')
sys.exit(bool(errors))
