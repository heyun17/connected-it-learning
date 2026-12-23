from pathlib import Path
import os,json,csv,tempfile,subprocess,shutil,uuid
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT); os.environ['HF_HOME']=str(ROOT)
import gradio as gr
import numpy as np
import soundfile as sf
from kokoro import KPipeline
SOURCE_VALUE=os.environ.get('KOKORO_SOURCE_DIR')
PLAN_VALUE=os.environ.get('KOKORO_PLAN_JSON')
if not SOURCE_VALUE or not PLAN_VALUE:
    raise RuntimeError('Set KOKORO_SOURCE_DIR and KOKORO_PLAN_JSON before launch.')
SOURCE=Path(SOURCE_VALUE).expanduser().resolve()
PLAN_PATH=Path(PLAN_VALUE).expanduser().resolve()
if not SOURCE.is_dir() or not PLAN_PATH.is_file():
    raise RuntimeError('KOKORO_SOURCE_DIR or KOKORO_PLAN_JSON does not exist.')
OUT=SOURCE/'retry_live'; OUT.mkdir(parents=True,exist_ok=True)
PLAN=json.loads(PLAN_PATH.read_text(encoding='utf-8'))
JOBS=[r for r in PLAN if r['action']=='retry_v3']
STATE=OUT/'review.json'
review=json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}
VOICE=os.environ.get('KOKORO_VOICE','af_heart')
LANG_CODE=os.environ.get('KOKORO_LANG_CODE','a')
SPEED=float(os.environ.get('KOKORO_SPEED','1.0'))
EXPECTED_MANIFEST_ROWS=int(os.environ.get('KOKORO_EXPECTED_MANIFEST_ROWS','1543'))
FFMPEG_VALUE=os.environ.get('KOKORO_FFMPEG')
FFMPEG=Path(FFMPEG_VALUE).expanduser().resolve() if FFMPEG_VALUE else ROOT/'ffmpeg.exe'
pipe=None
choices=['original','retry_v1','retry_v2','retry_v3_exact','retry_live']
def key(r): return r['audio_path']
def safe_relative(value):
    rel=Path(value)
    if rel.is_absolute() or not rel.parts or '..' in rel.parts or '\\\\' in value or ':' in value:
        raise ValueError(f'Unsafe relative audio path: {value!r}')
    target=(SOURCE/rel).resolve()
    if target != SOURCE and SOURCE not in target.parents:
        raise ValueError(f'Audio path escapes source directory: {value!r}')
    return target
def path(r,c):
    if c not in choices: raise ValueError(f'Unknown audio choice: {c}')
    rel=safe_relative(key(r))
    base=SOURCE if c=='original' else SOURCE/c
    target=(base/rel.relative_to(SOURCE)).resolve()
    if target != base.resolve() and base.resolve() not in target.parents:
        raise ValueError('Resolved audio path escapes selected directory.')
    return target
def existing(p): return str(p) if p.is_file() and p.stat().st_size else None
def save():
    tmp=STATE.with_suffix('.tmp'); tmp.write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(STATE)
def load(i):
    r=JOBS[int(i)]; s=review.get(key(r),{}); text=s.get('text',r['tts_text']); mode=s.get('mode','직접 음소' if 'ˈ' in text else '일반 텍스트')
    return (f"{int(i)+1}/{len(JOBS)} | {r['display_text']} | 확정 {len(review)}/{len(JOBS)}",r['note'],text,mode,*[existing(path(r,c)) for c in choices],s.get('choice','retry_live'),s.get('memo',''),s.get('phonemes',''))
def synth(i,text,mode):
    global pipe
    r=JOBS[int(i)]
    if not text.strip(): raise gr.Error('입력값이 비어 있습니다.')
    if pipe is None: pipe=KPipeline(lang_code=LANG_CODE)
    pieces=[]; actual=[]
    if mode=='직접 음소':
        model=pipe.model; pack=pipe.load_voice(VOICE).to(model.device)
        bad=set(text)-set(model.vocab)
        if bad: raise gr.Error('지원하지 않는 음소: '+repr(bad)+' — 입력을 직접 수정하세요.')
        if not 0<len(text)<=min(510,len(pack)): raise gr.Error('음소 길이 오류')
        a=KPipeline.infer(model,text,pack,SPEED); actual.append(text)
        if a is not None: pieces.append(a.detach().cpu().numpy().reshape(-1))
    else:
        for _,ps,a in pipe(text,voice=VOICE,speed=SPEED):
            actual.append(ps)
            if a is not None: pieces.append(a.detach().cpu().numpy().reshape(-1))
    if not pieces: raise gr.Error('음성 생성 실패')
    samples=np.concatenate(pieces)
    if not samples.size or not np.isfinite(samples).all(): raise gr.Error('잘못된 음성')
    target=path(r,'retry_live'); target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as d:
        wav=Path(d)/'a.wav'; mp3=Path(d)/'a.mp3'; sf.write(str(wav),samples,24000)
        subprocess.run([str(FFMPEG) if FFMPEG.is_file() else 'ffmpeg','-nostdin','-loglevel','error','-i',str(wav),'-ar','24000','-ac','1','-codec:a','libmp3lame','-b:a','192k',str(mp3)],check=True,timeout=60)
        if not mp3.stat().st_size: raise gr.Error('빈 MP3')
        mp3.replace(target)
    # Invalidate approval if a new candidate replaces the previous candidate.
    if key(r) in review and review[key(r)]['choice']=='retry_live': del review[key(r)]; save()
    meta={'text':text,'mode':mode,'phonemes':' | '.join(actual)}
    target.with_suffix('.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf-8')
    return str(target),meta['phonemes'],'retry_live','생성 완료. 재생 후 확정하세요.'
def approve(i,choice,memo):
    r=JOBS[int(i)]; p=path(r,choice)
    if not existing(p): raise gr.Error('선택한 음원이 없습니다.')
    meta=json.loads(p.with_suffix('.json').read_text(encoding='utf-8')) if choice=='retry_live' else {}
    review[key(r)]={'choice':choice,'memo':memo,**meta}; save()
    return min(int(i)+1,len(JOBS)-1),f'확정 {len(review)}/{len(JOBS)}'
def reject(i,memo):
    r=JOBS[int(i)]; review.pop(key(r),None); save(); return '수정 필요 — 다시 합성하거나 다른 음원을 선택하세요.'
def finalize():
    if any(key(r) not in review for r in JOBS): raise gr.Error('31개 모두 확정해야 합니다.')
    with (SOURCE/'manifest.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    if len(rows)!=EXPECTED_MANIFEST_ROWS or len({r['audio_path'] for r in rows})!=len(rows): raise gr.Error(f'원본 manifest 수량 오류: expected {EXPECTED_MANIFEST_ROWS}, got {len(rows)}')
    lookup={key(r):r for r in PLAN}; copies=[]
    for r in rows:
        rel=r['audio_path']; j=lookup.get(rel); c=j['action'] if j else 'original'; s=review.get(rel,{})
        if c=='retry_v3': c=s['choice']
        p=(SOURCE if c=='original' else SOURCE/c)/rel
        if not existing(p): raise gr.Error('누락: '+str(p))
        r['selected_source']=c
        if j and c!='original':
            r['tts_text']=s['text'] if c=='retry_live' else j['retry_v1_tts'] if c=='retry_v1' else j['phonemes'].replace('g',chr(0x261)) if c=='retry_v2' else j['tts_text']
            r['status']='created';r['error']=''
        copies.append((p,rel))
    final=SOURCE/'final'; staging=SOURCE/('final_building_'+uuid.uuid4().hex)
    if final.exists(): raise gr.Error('final 폴더가 이미 있습니다. 덮어쓰지 않습니다.')
    staging.mkdir()
    try:
        for p,rel in copies:
            dst=staging/rel;dst.parent.mkdir(exist_ok=True);shutil.copy2(p,dst)
        with (staging/'manifest.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        staging.rename(final)
    except Exception:
        shutil.rmtree(staging);raise
    return f'최종 1543개 저장: {final}'
with gr.Blocks(title='Kokoro 실시간 발음 검수') as app:
    gr.Markdown('# 실시간 발음 수정 및 확정')
    idx=gr.Dropdown(choices=[(f"{i+1}. {r['display_text']} ({r['kind']})",i) for i,r in enumerate(JOBS)],value=0,label='항목')
    heading=gr.Textbox(label='진행',interactive=False); note=gr.Textbox(label='기존 수정 지시',interactive=False)
    text=gr.Textbox(label='합성 입력 (그대로 전달)'); mode=gr.Radio(['일반 텍스트','직접 음소'],label='합성 방식')
    gr.Markdown('일반 텍스트: 영어 문장 그대로. 직접 음소: Kokoro 내부 음소만 입력. A는 직접 음소에서 에이이며 일반 텍스트에서는 관사로 읽힐 수 있습니다. 혼합 문자열은 자동 변환하지 않습니다.')
    gen=gr.Button('즉시 합성',variant='primary'); ps=gr.Textbox(label='실제 모델 음소',interactive=False)
    audios=[gr.Audio(label=c,type='filepath',interactive=False) for c in choices]
    choice=gr.Radio(choices,label='채택 음원',value='retry_live');memo=gr.Textbox(label='메모');status=gr.Textbox(label='상태',interactive=False)
    with gr.Row():
        prev=gr.Button('이전'); good=gr.Button('정상 / 확정 후 다음',variant='primary'); bad=gr.Button('수정 필요'); nxt=gr.Button('다음')
    final=gr.Button('최종 1543개 정리')
    outputs=[heading,note,text,mode,*audios,choice,memo,ps]
    app.load(load,idx,outputs);idx.change(load,idx,outputs)
    gen.click(synth,[idx,text,mode],[audios[-1],ps,choice,status]);good.click(approve,[idx,choice,memo],[idx,status]);bad.click(reject,[idx,memo],status)
    prev.click(lambda i:max(0,int(i)-1),idx,idx);nxt.click(lambda i:min(len(JOBS)-1,int(i)+1),idx,idx);final.click(finalize,None,status)
if __name__=='__main__': app.queue().launch(server_name='127.0.0.1',inbrowser=True,share=False)