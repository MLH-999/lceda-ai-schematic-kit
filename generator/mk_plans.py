# -*- coding: utf-8 -*-
import json, os, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, '1217生成器改造验收')
G = os.path.join(ROOT, '_gen')
O = os.path.join(G, 'out')

def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(obj, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------------- F407 plans ----------------
L = json.load(open(os.path.join(G, 'layout_f407.json'), encoding='utf-8'))
blocks = [
 dict(id='MCU', refs=['U1'], purpose='STM32F407VET6TR 主控（LQFP-100，横放 rot90）', localNets=[], note='左侧 VDD×6+VDDA 接 3V3 去耦母线；右侧 VSS×4+VSSA 经 VSS 母线接 GND 符号；顶部为 HSE/VCAP/BOOT/NRST/SWD 接口，底部为 LSE 接口；其余 76 脚 NC'),
 dict(id='HSE', refs=['Y1', 'C13', 'C14'], purpose='8MHz 高速晶振 + 2×22pF 负载电容', localNets=['XI', 'XO'], note='Y1.1/C13.1/U1.12 同网；Y1.3/C14.1/U1.13 同网；C13.2/C14.2/Y1.2/Y1.4 各自就近接 GND 符号'),
 dict(id='LSE', refs=['Y2', 'C15', 'C16'], purpose='32.768kHz RTC 晶振 + 2×12pF 负载电容', localNets=['XI32', 'XO32'], note='U1.8/U1.9 直接走线到 C15/C16/Y2；GND 用符号'),
 dict(id='VCAP', refs=['C11', 'C12'], purpose='VCAP_1 / VCAP_2 内核稳压电容（2.2uF）', localNets=['VCAP1', 'VCAP2'], note='每颗电容单独走线到对应 VCAP 引脚，另一端接 GND 符号'),
 dict(id='RESET', refs=['R1', 'C17'], purpose='NRST 10k 上拉 + 100nF 滤波', localNets=['NRST'], note='U1.14 → R1.2 → C17.1 一条实体线；R1.1 用 3V3 标签；C17.2 接 GND 符号'),
 dict(id='BOOT', refs=['R2'], purpose='BOOT0 10k 下拉', localNets=['BOOT0'], note='U1.94 → R2.1 实体线；R2.2 接 GND 符号'),
 dict(id='LDO', refs=['U2', 'C1', 'C2'], purpose='AMS1117-3.3：5V → 3.3V，输入/输出各 10uF', localNets=['5V', '3V3'], note='U2.3 → C1.1 走线(5V)；U2.4 → C2.1 走线(3V3)；U2.2 用 3V3 标签；GND 用符号'),
 dict(id='DECOUPLING', refs=['C3', 'C4', 'C5', 'C6', 'C7', 'C8', 'C9', 'C10'], purpose='主控去耦组：C3–C8=6×100nF（VDD×6）、C9=1uF（VDDA）、C10=100nF（VREF+）', localNets=['3V3'], note='8 颗电容在左侧排成一列：右轨 3V3 母线接 U1 的 6 个 VDD + VDDA（7 条短线），左轨 GND 母线接 GND 符号；母线由同名网络 3V3 与其它块连接'),
 dict(id='LED', refs=['R3', 'D1'], purpose='3V3 电源指示灯（1k 限流 + 红色 LED）', localNets=['LED'], note='R3.2 → D1.1 走线(LED)；R3.1 用 3V3 标签；D1.2 接 GND 符号'),
 dict(id='SWD', refs=['J1'], purpose='SWD 下载口（3V3/SWIO/SWCK/GND）', localNets=['SWIO', 'SWCK'], note='接口放图面右侧边缘；3V3/SWIO/SWCK 用文本标签；GND 经短走线到 GND 符号'),
 dict(id='PWR_IN', refs=['J2'], purpose='电源接口（5V/GND/3V3/GND）', localNets=['5V'], note='接口放图面右侧边缘；5V/3V3 用文本标签；两个 GND 脚并到同一条短走线再接 GND 符号'),
]
wjson(os.path.join(OUT, '02-生成器修改', 'plans', 'F407-design-intent.json'), {
  'board': 'STM32F407VET6 系统板 (Board2/Schematic2/P1)', 'pageSize': 'A4 1170x825',
  'blocks': blocks,
  'signals': {
    'XI': 'U1.12 PH0 → Y1.1 → C13.1（HSE）', 'XO': 'U1.13 PH1 → Y1.3 → C14.1（HSE）',
    'XI32': 'U1.8 PC14 → C15.1 → Y2.1（LSE）', 'XO32': 'U1.9 PC15 → C16.1 → Y2.2（LSE）',
    'NRST': 'U1.14 → R1.2 → C17.1（RESET）', 'BOOT0': 'U1.94 → R2.1（BOOT）',
    'VCAP1': 'U1.49 → C11.1', 'VCAP2': 'U1.73 → C12.1',
    'LED': 'R3.2 → D1.1', 'SWIO': 'U1.72 → J1.2（标签）', 'SWCK': 'U1.76 → J1.3（标签）',
    '5V': 'J2.1 → U2.3 → C1.1', '3V3': 'U2.2/U2.4 → C2.1 → 去耦母线(U1 VDD×6+VDDA+C3–C10) → R1.1/R3.1/J1.1/J2.3',
    'GND': '18 个三横线地符号：HSE×4、VCAP×2、RESET×1、BOOT×1、LED×1、LSE×2、LDO×3、VSS 母线×1、去耦 GND 母线×1、J1×1、J2×1、输出 GND 母线×1'
  },
  'unusedPins': 'U1 的 76 个未用脚全部 setNoConnect（NC）；目标网表里这些脚 net 为空，逐脚核对一致'
})

block_of = {}
for b in blocks:
    for r in b['refs']: block_of[r] = b['id']
place = []
for p in L['parts']:
    place.append(dict(ref=p['ref'], block=block_of.get(p['ref'], ''), value=p.get('value', ''), lcsc=p['lcsc'], x=p['x'], y=p['y'], rotation=p['rot']))
wjson(os.path.join(OUT, '02-生成器修改', 'plans', 'F407-placement-plan.json'), {
  'page': 'A4 1170x825（EDA 坐标 y 向上；截图里 y 大的在上）',
  'strategy': [
    'U1 固定在原页面中心 (585,450) rot90 —— 与旧版同一主控位置/朝向，避免整体推倒重来；所有外围块围绕它的真实引脚位置布置。',
    '块按引脚就近：HSE 在 U1 顶侧 12/13 脚外；VCAP 在 49/73 脚外；RESET 在 14 脚外；BOOT 在 94 脚外；LSE 在底侧 8/9 脚外；LDO 在下方；去耦列在左侧 VDD 列外。',
    '去耦列 x=170、3V3 母线 x=230（紧邻 U1 左侧 x=280 的 VDD 引脚），GND 母线 x=110；电容纵向 50 间隔（本体高 21，留 29）。',
    '电源/地/接口块放图面边缘：J1/J2 在右侧边缘 x=1040；LED 在右上；HSE 在左上角。',
    '间距按实测符号本体/引脚/标签尺寸计算（见 bodies/pins 字段）；旧版“水平阻容间距≥110”只适用于 addNetLabel 自动 30 长导线的碰撞场景，本版实体布线不再套用该规则。'
  ],
  'parts': place,
  'bodies': L['bodies'], 'pins': L['pins']
})

# route plan from wires
def route_plan(L, label_notes):
    nets = {}
    for w in L['wires']:
        key = w['net'] if w['net'] else '(branch/GND)'
        nets.setdefault(key, []).append({'pts': w['pts'], 'why': w['why']})
    return nets

f407_nets = route_plan(L, {})
wjson(os.path.join(OUT, '02-生成器修改', 'plans', 'F407-route-plan.json'), {
  'rule': '局部功能块（HSE/LSE/VCAP/RESET/BOOT/LDO/LED 与主控去耦）默认实体导线；高扇出电源 3V3 与远距离接口(SWD 的 SWIO/SWCK、5V、3V3) 用纯文字标签；全局 GND 一律三横线地符号，不用 GND 文本标签（lint 的 LBL-GND 规则：页面已有地符号时 GND 标签算多余）。',
  'wires': L['wires'],
  'labels': L['labels'],
  'flags': L['flags'],
  'notes': [
    '每个 WIRE 网的第一段 create 带 net 名；后续分支不带 net（落在已有导线上自动跟随网络）——同一 WIRE 组重复传 net 会 DRC ONENETNAME。',
    '实体导线坐标全为 5/10 栅格；导线从引脚连接点沿引脚轴向引出，再拐弯。',
    '线宽/颜色用默认；无手工加 junction：create 的 T 型落点会自动打断并渲染结点。',
    '3V3 去耦母线为独立命名导线组（net=3V3）；其余 3V3 标签打在 U1.6/U1.21/R1.1/R3.1/U2.2/J2.3/J1.1 引脚上（addNetLabel，自动 30 长引线+文字）。',
    'GND：18 个地符号 + 走线，无 GND 文本标签。'
  ]
})

# ---------------- TPS plans ----------------
T = json.load(open(os.path.join(G, 'layout_tps.json'), encoding='utf-8'))
tblocks = [
 dict(id='VIN_INPUT', refs=['C1', 'C2', 'C3'], purpose='12V 输入去耦：2×10uF/50V 1206 X7R + 100nF/50V 0603', localNets=['VIN_12V'], note='VIN_12V 母线（x=230→520→U1.3）；C1/C2/C3 上端接母线、下端汇到输入 GND 母线再接符号'),
 dict(id='UVLO_EN', refs=['R3', 'R4'], purpose='EN 分压（UVLO）：511k 上 / 80.6k 下 → 约 8V 起、7V 停', localNets=['EN'], note='R3 上端接 VIN_12V 母线；R3/R4 中点经 EN 线进 U1.2；R4 下端接 GND 符号'),
 dict(id='CONVERTER', refs=['U1'], purpose='TPS62933FDRLR 3A 同步降压（FCCM 版，带 SS 脚）', localNets=['SW', 'BST', 'SS', 'FB'], note='RT 脚悬空 = 500kHz → NC；其余 7 脚全部实体走线'),
 dict(id='BST', refs=['C6'], purpose='自举电容 100nF（BST–SW）', localNets=['BST', 'SW'], note='C6.1 接 BST 线，C6.2 回 SW 线'),
 dict(id='SOFT_START', refs=['C7'], purpose='软启动电容 33nF → tSS≈5ms（SS–GND）', localNets=['SS'], note='SS 线从 U1.7 上绕到 C7.1；C7.2 接 GND 符号'),
 dict(id='INDUCTOR', refs=['L1'], purpose='功率电感 6.8uH（Würth 74439346068，Isat 10A / Irms 6.5A）', localNets=['SW', 'VOUT_5V'], note='SW 线 U1.5 → L1.1；L1.2 上引到 VOUT 母线'),
 dict(id='OUTPUT', refs=['C4', 'C5'], purpose='输出电容 2×22uF/35V 1206 X5R（并联，有效容值按直流偏压降额后仍≥25uF 目标）', localNets=['VOUT_5V'], note='C4/C5 上端接 VOUT_5V 母线，下端汇到输出 GND 母线→符号'),
 dict(id='FEEDBACK', refs=['R1', 'R2', 'C8'], purpose='反馈分压 R1=53.6k / R2=10.2k → 0.8×(1+53.6/10.2)=5.004V；C8=10pF 前馈', localNets=['FB', 'VOUT_5V'], note='R1 上端接 VOUT_5V 母线；R1/R2 中点即 FB 节点，接 U1.8 与 C8.2；C8.1 接 VOUT_5V 母线'),
]
tblock_of = {}
for b in tblocks:
    for r in b['refs']: tblock_of[r] = b['id']
tplace = [dict(ref=p['ref'], block=tblock_of.get(p['ref'], ''), value=p.get('value', ''), lcsc=p['lcsc'], x=p['x'], y=p['y'], rotation=p['rot']) for p in T['parts']]
wjson(os.path.join(OUT, '02-生成器修改', 'plans', 'TPS62933F-design-intent.json'), {
  'board': 'TPS62933F 12V转5V3A DCDC 验证 (Board2/Schematic2/P1)', 'pageSize': 'A4 1170x825',
  'blocks': tblocks,
  'signals': {
    'VIN_12V': '12V 输入：C1/C2/C3 → U1.3 VIN；R3 上端；网络名以导线名显示为 VIN_12V',
    'VOUT_5V': '5V 输出：L1.2 → C4/C5 → R1.1 → C8.1；网络名以导线名显示为 VOUT_5V',
    'SW': 'U1.5 → L1.1 → C6.2', 'BST': 'U1.6 → C6.1', 'SS': 'U1.7 → C7.1',
    'FB': 'U1.8 → R1/R2 中点 → C8.2', 'EN': 'R3/R4 中点 → U1.2',
    'GND': '7 个三横线地符号：输入 GND 母线、U1.4、R4.2、C7.2、输出 GND 母线（2 个：左端 870,440 与右端 1010,460 各自接地）、R2.1'
  },
  'unusedPins': 'U1.1 RT：数据手册“float for 500 kHz”，设计选 500kHz → RT 悬空 → NC 1 个。其余全部引脚使用。'
})
wjson(os.path.join(OUT, '02-生成器修改', 'plans', 'TPS62933F-placement-plan.json'), {
  'page': 'A4 1170x825（EDA 坐标 y 向上）',
  'strategy': [
    '横向能量流：左→右：VIN 输入(C1/C2/C3, R3/R4) → U1 → SW/L1 → VOUT 母线 → C4/C5；反馈分压 R1/R2/C8 挂在 VOUT 母线下、U1 右侧。',
    '输入电容列 x=300/380/460、VIN 母线 y=500、输入 GND 母线 y=410；U1 中心 (600,450) rot0；SW 线 y=435；VOUT 母线 y=560；输出 GND 母线 y=440。',
    'U1 引脚间距仅 10：SW/BST/SS/FB 四条线用不同 x 位置错开（SW 直走；BST x=680；SS x=670 上绕；FB 从 y=465 出线）。',
    '所有器件本体/引脚/地符号尺寸来自实测（见 bodies/pins）；离线几何检查无本体相交、无导线穿体、无地符号压线。'
  ],
  'parts': tplace, 'bodies': T['bodies'], 'pins': T['pins']
})
wjson(os.path.join(OUT, '02-生成器修改', 'plans', 'TPS62933F-route-plan.json'), {
  'rule': '功率路径（VIN 母线、SW、L1、VOUT 母线、输出/输入 GND）与反馈/使能/软启动/自举全部用实体导线；全局 GND 用三横线地符号（7 个）；VIN_12V / VOUT_5V 作为跨区接口网络名由导线 net 名显示（未使用 addNetLabel 文本标签）。',
  'wires': T['wires'], 'flags': T['flags'], 'labels': T['labels'],
  'notes': ['所有 33 条 WIRE 均带 why 字段（见 wires[].why）；net 只在每组第一段显式给名。',
            'VIN_12V 网络名显示在 VIN 母线上；VOUT_5V 显示在 VOUT 母线上（截图可见）。',
            '已知取舍：U1 右侧引脚密度大，SS/FB 走线与 BST/VOUT 存在平面交叉（交叉无结点=不连通，EDA 允许；网表比对 0 差）。']
})

print('plans written')
