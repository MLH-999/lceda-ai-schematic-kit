# -*- coding: utf-8 -*-
import json, os, shutil, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, '1217生成器改造验收')
G = os.path.join(ROOT, '_gen'); O = os.path.join(G, 'out')

def cp(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)

def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(obj, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------- F407 netlist comparison ----------
base = json.load(open(os.path.join(O, 'p0_baseline.json'), encoding='utf-8'))['value']
nl = json.loads(base['netlistJ'])
target = {}
for k, c in nl['components'].items():
    d = c['props']['Designator']
    for pn, info in c['pinInfoMap'].items():
        target[d + '.' + str(info['number'])] = str(info.get('net') or '')
fin = json.load(open(os.path.join(O, 'f407_FINAL.json'), encoding='utf-8'))['value']
actual = {}
for d, row in fin['net'].items():
    for pn, x in row.items(): actual[d + '.' + pn] = x['net']
diff = [dict(pin=k, target=target.get(k, ''), actual=actual.get(k, '')) for k in sorted(set(target) | set(actual)) if target.get(k, '') != actual.get(k, '')]
wjson(os.path.join(OUT, '03-F407-AB复验', 'F407-网表对比.json'), {
  'note': '目标 = 2026-12-17 10:37 冻结的基线回读（旧版实际网表，不是完成记录里的文字）；实际 = 新版重建后 JLCEDA 网表 getNetlist("JLCEDA") 的 components[].pinInfoMap[].net',
  'pinCount': len(target), 'targetNamedPins': sum(1 for v in target.values() if v), 'actualNamedPins': sum(1 for v in actual.values() if v),
  'diffCount': len(diff), 'diff': diff, 'target': target, 'actual': actual})

# ---------- TPS netlist comparison ----------
T = json.load(open(os.path.join(G, 'layout_tps.json'), encoding='utf-8'))
tgt = T['target']
tfix = json.load(open(os.path.join(O, 'tps_fix1.json'), encoding='utf-8'))['value']
tact = {}
for d, row in tfix['net'].items():
    for pn, x in row.items(): tact[d + '.' + pn] = x['net']
tdiff = [dict(pin=k, target=tgt.get(k, ''), actual=tact.get(k, '')) for k in sorted(set(tgt) | set(tact)) if tgt.get(k, '') != tact.get(k, '')]
wjson(os.path.join(OUT, '04-TPS62933F-新增验证', 'TPS62933F-网表对比.json'), {
  'note': '目标 = 设计目标网表（layout_tps.json 的 target，按数据手册引脚功能人工定义）；实际 = EDA 网表 getNetlist("JLCEDA") pinInfoMap[].net',
  'pinCount': len(tgt), 'targetNamedPins': sum(1 for v in tgt.values() if v), 'actualNamedPins': sum(1 for v in tact.values() if v),
  'diffCount': len(tdiff), 'diff': tdiff, 'target': tgt, 'actual': tact})

# ---------- copy artifacts ----------
cp(os.path.join(ROOT, '1217第一成品扩展包', 'F407_FINAL.png'), os.path.join(OUT, '01-现状与基线', 'F407-旧版-最终截图.png'))
cp(os.path.join(OUT, '01-现状与基线', 'F407-旧版-最终截图.png'), os.path.join(OUT, '03-F407-AB复验', 'F407-旧版-最终截图.png'))
cp(os.path.join(O, 'shotdbg4.png'), os.path.join(OUT, '03-F407-AB复验', 'F407-新版-最终截图.png'))
for n in ['crop_top', 'crop_bot', 'crop_left', 'crop_right']:
    cp(os.path.join(O, n + '.png'), os.path.join(OUT, '03-F407-AB复验', '局部截图', 'F407-' + n.replace('crop_', '') + '.png'))
for n in ['poc_hse_fix3', 'poc_ldo', 'poc_reset']:
    cp(os.path.join(O, n + '.png'), os.path.join(OUT, '03-F407-AB复验', 'POC', n + '.png'))
    cp(os.path.join(O, n + '.json'), os.path.join(OUT, '03-F407-AB复验', 'POC', n + '.json'))
cp(os.path.join(O, 'f407_FINAL.json'), os.path.join(OUT, '03-F407-AB复验', 'F407-最终回读.json'))
cp(os.path.join(O, 'patch_f407.json'), os.path.join(OUT, '03-F407-AB复验', 'F407-补丁与复验日志.json'))
cp(os.path.join(O, 'f407_FINAL_verify.png'), os.path.join(OUT, '03-F407-AB复验', 'F407-新版-最终截图-重启会话后复验帧.png'))
# TPS
cp(os.path.join(O, 'tps_final.png'), os.path.join(OUT, '04-TPS62933F-新增验证', 'TPS62933F-最终截图.png'))
for n in ['tps_crop_mid', 'tps_crop_left']:
    cp(os.path.join(O, n + '.png'), os.path.join(OUT, '04-TPS62933F-新增验证', '局部截图', n.replace('tps_crop_', 'TPS-') + '.png'))
cp(os.path.join(O, 'tps_fix1.json'), os.path.join(OUT, '04-TPS62933F-新增验证', 'TPS62933F-最终回读.json'))
cp(os.path.join(O, 'tps_phase2.json'), os.path.join(OUT, '04-TPS62933F-新增验证', 'TPS62933F-构建日志.json'))
cp(os.path.join(O, 'tps_phase2.png'), os.path.join(OUT, '04-TPS62933F-新增验证', 'TPS62933F-构建后截图-未加末端地符号.png'))

# generator sources
gd = os.path.join(OUT, '02-生成器修改', 'generator')
os.makedirs(gd, exist_ok=True)
for n in ['layout_f407.py', 'layout_tps.py', 'mk_build_f407.py', 'mk_build_tps.py', 'mk_tps_phase2.py', 'mk_plans.py', 'mk_reports.py',
          'sim_f407.py', 'check2.py', 'verify_f407.js', 'patch_f407.js', 'tps_phase2.js', 'tps_fix1.js', 'tps_shot.js', 'build_f407.js', 'build_tps.js', 'layout_f407.json', 'layout_tps.json', 'run.ps1']:
    p = os.path.join(G, n)
    if os.path.exists(p): cp(p, os.path.join(gd, n))
# legacy generator pieces (what actually produced the old F407)
ld = os.path.join(OUT, '01-现状与基线', '旧生成端-复原')
os.makedirs(ld, exist_ok=True)
for n in ['_f407_clean_reset.js', '_f407_lab_tail.js', '_f407_final.js', '_f407_place.js', '_f407_pins_rot90.json', '_f407_pins.json']:
    p = os.path.join(ROOT, n)
    if os.path.exists(p): cp(p, os.path.join(ld, n))

print('copied')
