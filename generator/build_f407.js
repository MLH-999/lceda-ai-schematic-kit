
// F407 v2 generator build — plan-driven: layout_f407.json -> place -> wire -> flag -> label -> NC -> attr -> verify
var LAYOUT = {"parts": [{"ref": "U1", "lcsc": "C5269943", "x": 585, "y": 450, "rot": 90, "value": ""}, {"ref": "Y1", "lcsc": "C5310727", "x": 340, "y": 300, "rot": 90, "value": "8MHz"}, {"ref": "C13", "lcsc": "C2167297", "x": 410, "y": 250, "rot": 0, "value": "22pF"}, {"ref": "C14", "lcsc": "C2167297", "x": 390, "y": 340, "rot": 0, "value": "22pF"}, {"ref": "C11", "lcsc": "C5348844", "x": 490, "y": 300, "rot": 0, "value": "2.2uF"}, {"ref": "C12", "lcsc": "C5348844", "x": 490, "y": 360, "rot": 0, "value": "2.2uF"}, {"ref": "R1", "lcsc": "C50097730", "x": 660, "y": 300, "rot": 0, "value": "10kΩ"}, {"ref": "C17", "lcsc": "C56174830", "x": 740, "y": 300, "rot": 0, "value": "100nF"}, {"ref": "R2", "lcsc": "C50097730", "x": 620, "y": 340, "rot": 0, "value": "10kΩ"}, {"ref": "R3", "lcsc": "C49238115", "x": 900, "y": 300, "rot": 0, "value": "1kΩ"}, {"ref": "D1", "lcsc": "C2286", "x": 1000, "y": 300, "rot": 180, "value": ""}, {"ref": "J1", "lcsc": "C54876669", "x": 1040, "y": 470, "rot": 0, "value": ""}, {"ref": "J2", "lcsc": "C54876669", "x": 1040, "y": 600, "rot": 0, "value": ""}, {"ref": "C3", "lcsc": "C56174830", "x": 170, "y": 250, "rot": 180, "value": "100nF"}, {"ref": "C4", "lcsc": "C56174830", "x": 170, "y": 300, "rot": 180, "value": "100nF"}, {"ref": "C5", "lcsc": "C56174830", "x": 170, "y": 350, "rot": 180, "value": "100nF"}, {"ref": "C6", "lcsc": "C56174830", "x": 170, "y": 400, "rot": 180, "value": "100nF"}, {"ref": "C7", "lcsc": "C56174830", "x": 170, "y": 450, "rot": 180, "value": "100nF"}, {"ref": "C8", "lcsc": "C56174830", "x": 170, "y": 500, "rot": 180, "value": "100nF"}, {"ref": "C9", "lcsc": "C54824972", "x": 170, "y": 550, "rot": 180, "value": "1uF"}, {"ref": "C10", "lcsc": "C56174830", "x": 170, "y": 600, "rot": 180, "value": "100nF"}, {"ref": "U2", "lcsc": "C6186", "x": 660, "y": 600, "rot": 0, "value": ""}, {"ref": "C1", "lcsc": "C56112064", "x": 530, "y": 600, "rot": 180, "value": "10uF"}, {"ref": "C2", "lcsc": "C56112064", "x": 820, "y": 600, "rot": 0, "value": "10uF"}, {"ref": "Y2", "lcsc": "C7496559", "x": 350, "y": 600, "rot": 0, "value": "32.768kHz"}, {"ref": "C15", "lcsc": "C3887738", "x": 280, "y": 600, "rot": 180, "value": "12pF"}, {"ref": "C16", "lcsc": "C3887738", "x": 430, "y": 600, "rot": 0, "value": "12pF"}], "wires": [{"net": "XI", "pts": [340, 400, 340, 380, 310, 380, 310, 250, 390, 250], "why": "U1.12 -> C13.1"}, {"net": null, "pts": [350, 250, 350, 270], "why": "XI branch -> Y1.1 (follows XI)"}, {"net": "XO", "pts": [350, 400, 350, 390, 370, 390, 370, 340], "why": "U1.13 -> C14.1"}, {"net": null, "pts": [370, 340, 330, 340, 330, 330], "why": "XO branch -> Y1.3 (follows XO)"}, {"net": null, "pts": [430, 250, 450, 250, 450, 280], "why": "C13.2 -> GND flag"}, {"net": null, "pts": [410, 340, 440, 340], "why": "C14.2 -> GND flag"}, {"net": null, "pts": [350, 330, 350, 360], "why": "Y1.2 -> GND flag"}, {"net": null, "pts": [330, 270, 330, 240, 280, 240, 280, 270], "why": "Y1.4 -> GND flag"}, {"net": "VCAP1", "pts": [420, 400, 420, 330, 470, 330, 470, 300], "why": "U1.49 -> C11.1"}, {"net": "VCAP2", "pts": [430, 400, 430, 370, 470, 370, 470, 360], "why": "U1.73 -> C12.1"}, {"net": null, "pts": [510, 300, 570, 300], "why": "C11.2 -> GND flag"}, {"net": null, "pts": [510, 360, 570, 360], "why": "C12.2 -> GND flag"}, {"net": "NRST", "pts": [470, 400, 470, 390, 680, 390, 680, 300], "why": "U1.14 -> R1.2"}, {"net": null, "pts": [680, 300, 720, 300], "why": "R1.2 -> C17.1 (follows NRST)"}, {"net": null, "pts": [760, 300, 790, 300, 790, 330], "why": "C17.2 -> GND flag"}, {"net": "BOOT0", "pts": [460, 400, 460, 380, 590, 380, 590, 340, 600, 340], "why": "U1.94 -> R2.1"}, {"net": null, "pts": [640, 340, 660, 340], "why": "R2.2 -> GND flag"}, {"net": "LED", "pts": [920, 300, 980, 300], "why": "R3.2 -> D1.1"}, {"net": null, "pts": [1020, 300, 1050, 300, 1050, 330], "why": "D1.2 -> GND flag"}, {"net": "XI32", "pts": [470, 500, 470, 530, 300, 530, 300, 600], "why": "U1.8 -> C15.1"}, {"net": null, "pts": [300, 600, 325, 600], "why": "C15.1 -> Y2.1 (follows XI32)"}, {"net": "XO32", "pts": [480, 500, 480, 560, 410, 560, 410, 600], "why": "U1.9 -> C16.1"}, {"net": null, "pts": [365, 600, 410, 600], "why": "Y2.2 -> C16.1 (follows XO32)"}, {"net": null, "pts": [260, 600, 240, 600, 240, 630], "why": "C15.2 -> GND flag"}, {"net": null, "pts": [450, 600, 450, 630], "why": "C16.2 -> GND flag"}, {"net": "5V", "pts": [615, 590, 570, 590, 570, 600, 550, 600], "why": "U2.3 -> C1.1"}, {"net": "3V3", "pts": [705, 600, 800, 600], "why": "U2.4 -> C2.1"}, {"net": null, "pts": [510, 600, 480, 600, 480, 630], "why": "C1.2 -> GND flag"}, {"net": null, "pts": [840, 600, 870, 600, 870, 630], "why": "C2.2 -> GND flag"}, {"net": null, "pts": [615, 610, 590, 610, 590, 650], "why": "U2.1 -> GND flag"}, {"net": null, "pts": [920, 430, 920, 500], "why": "VSS rail"}, {"net": null, "pts": [890, 430, 920, 430], "why": "U1 VSS pin -> rail"}, {"net": null, "pts": [890, 440, 920, 440], "why": "U1 VSS pin -> rail"}, {"net": null, "pts": [890, 450, 920, 450], "why": "U1 VSS pin -> rail"}, {"net": null, "pts": [890, 460, 920, 460], "why": "U1 VSS pin -> rail"}, {"net": null, "pts": [890, 470, 920, 470], "why": "U1 VSS pin -> rail"}, {"net": "3V3", "pts": [230, 250, 230, 600], "why": "3V3 rail (decoupling bank)"}, {"net": null, "pts": [190, 250, 230, 250], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [190, 300, 230, 300], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [190, 350, 230, 350], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [190, 400, 230, 400], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [190, 450, 230, 450], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [190, 500, 230, 500], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [190, 550, 230, 550], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [190, 600, 230, 600], "why": "cap 3V3 pin -> rail"}, {"net": null, "pts": [280, 420, 230, 420], "why": "U1 VDD/VDDA pin -> 3V3 rail"}, {"net": null, "pts": [280, 430, 230, 430], "why": "U1 VDD/VDDA pin -> 3V3 rail"}, {"net": null, "pts": [280, 440, 230, 440], "why": "U1 VDD/VDDA pin -> 3V3 rail"}, {"net": null, "pts": [280, 450, 230, 450], "why": "U1 VDD/VDDA pin -> 3V3 rail"}, {"net": null, "pts": [280, 460, 230, 460], "why": "U1 VDD/VDDA pin -> 3V3 rail"}, {"net": null, "pts": [280, 470, 230, 470], "why": "U1 VDD/VDDA pin -> 3V3 rail"}, {"net": null, "pts": [280, 480, 230, 480], "why": "U1 VDD/VDDA pin -> 3V3 rail"}, {"net": null, "pts": [110, 250, 110, 630], "why": "GND rail (decoupling bank)"}, {"net": null, "pts": [150, 250, 110, 250], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [150, 300, 110, 300], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [150, 350, 110, 350], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [150, 400, 110, 400], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [150, 450, 110, 450], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [150, 500, 110, 500], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [150, 550, 110, 550], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [150, 600, 110, 600], "why": "cap GND pin -> GND rail"}, {"net": null, "pts": [1020, 455, 960, 455], "why": "J1.4 -> GND flag"}, {"net": null, "pts": [1020, 605, 970, 605], "why": "J2.2 -> GND node"}, {"net": null, "pts": [1020, 585, 970, 585], "why": "J2.4 -> GND node"}, {"net": null, "pts": [970, 585, 970, 640], "why": "J2 GND node -> GND flag"}], "flags": [[450, 280], [440, 340], [350, 360], [280, 270], [570, 300], [570, 360], [790, 330], [1050, 330], [240, 630], [450, 630], [480, 630], [870, 630], [590, 650], [920, 500], [110, 630], [660, 340], [960, 455], [970, 640]], "labels": [{"net": "3V3", "ref": "U1", "pin": "6", "_end": [380, 370]}, {"net": "3V3", "ref": "U1", "pin": "21", "_end": [390, 370]}, {"net": "3V3", "ref": "R1", "pin": "1", "_end": [610, 300]}, {"net": "3V3", "ref": "R3", "pin": "1", "_end": [850, 300]}, {"net": "3V3", "ref": "U2", "pin": "2", "_end": [585, 600]}, {"net": "3V3", "ref": "J2", "pin": "3", "_end": [990, 595]}, {"net": "5V", "ref": "J2", "pin": "1", "_end": [990, 615]}, {"net": "SWIO", "ref": "U1", "pin": "72", "_end": [630, 370]}, {"net": "SWCK", "ref": "U1", "pin": "76", "_end": [640, 370]}, {"net": "SWIO", "ref": "J1", "pin": "2", "_end": [990, 475]}, {"net": "SWCK", "ref": "J1", "pin": "3", "_end": [990, 465]}, {"net": "3V3", "ref": "J1", "pin": "1", "_end": [990, 485]}], "pins": {"U1": {"12": [340, 400], "13": [350, 400], "6": [380, 400], "21": [390, 400], "49": [420, 400], "73": [430, 400], "94": [460, 400], "14": [470, 400], "23": [500, 400], "24": [510, 400], "25": [520, 400], "26": [530, 400], "29": [540, 400], "30": [550, 400], "31": [560, 400], "32": [570, 400], "67": [580, 400], "68": [590, 400], "69": [600, 400], "70": [610, 400], "71": [620, 400], "72": [630, 400], "76": [640, 400], "77": [650, 400], "35": [680, 400], "36": [690, 400], "37": [700, 400], "89": [710, 400], "90": [720, 400], "91": [730, 400], "92": [740, 400], "93": [750, 400], "95": [760, 400], "96": [770, 400], "47": [780, 400], "48": [790, 400], "51": [800, 400], "52": [810, 400], "53": [820, 400], "54": [830, 400], "46": [840, 500], "45": [830, 500], "44": [820, 500], "43": [810, 500], "42": [800, 500], "41": [790, 500], "40": [780, 500], "39": [770, 500], "38": [760, 500], "5": [750, 500], "4": [740, 500], "3": [730, 500], "2": [720, 500], "1": [710, 500], "98": [700, 500], "97": [690, 500], "62": [660, 500], "61": [650, 500], "60": [640, 500], "59": [630, 500], "58": [620, 500], "57": [610, 500], "56": [600, 500], "55": [590, 500], "88": [580, 500], "87": [570, 500], "86": [560, 500], "85": [550, 500], "84": [540, 500], "83": [530, 500], "82": [520, 500], "81": [510, 500], "9": [480, 500], "8": [470, 500], "7": [460, 500], "80": [450, 500], "79": [440, 500], "78": [430, 500], "66": [420, 500], "65": [410, 500], "64": [400, 500], "63": [390, 500], "34": [380, 500], "33": [370, 500], "18": [360, 500], "17": [350, 500], "16": [340, 500], "15": [330, 500], "10": [890, 430], "27": [890, 440], "74": [890, 450], "99": [890, 460], "20": [890, 470], "22": [280, 480], "100": [280, 470], "75": [280, 460], "50": [280, 450], "28": [280, 440], "19": [280, 430], "11": [280, 420]}, "Y1": {"1": [350, 270], "3": [330, 330], "4": [330, 270], "2": [350, 330]}, "C13": {"1": [390, 250], "2": [430, 250]}, "C14": {"1": [370, 340], "2": [410, 340]}, "C11": {"1": [470, 300], "2": [510, 300]}, "C12": {"1": [470, 360], "2": [510, 360]}, "R1": {"2": [680, 300], "1": [640, 300]}, "C17": {"1": [720, 300], "2": [760, 300]}, "R2": {"2": [640, 340], "1": [600, 340]}, "R3": {"2": [920, 300], "1": [880, 300]}, "D1": {"2": [1020, 300], "1": [980, 300]}, "J1": {"1": [1020, 485], "2": [1020, 475], "3": [1020, 465], "4": [1020, 455]}, "J2": {"1": [1020, 615], "2": [1020, 605], "3": [1020, 595], "4": [1020, 585]}, "C3": {"1": [190, 250], "2": [150, 250]}, "C4": {"1": [190, 300], "2": [150, 300]}, "C5": {"1": [190, 350], "2": [150, 350]}, "C6": {"1": [190, 400], "2": [150, 400]}, "C7": {"1": [190, 450], "2": [150, 450]}, "C8": {"1": [190, 500], "2": [150, 500]}, "C9": {"1": [190, 550], "2": [150, 550]}, "C10": {"1": [190, 600], "2": [150, 600]}, "U2": {"1": [615, 610], "2": [615, 600], "3": [615, 590], "4": [705, 600]}, "C1": {"1": [550, 600], "2": [510, 600]}, "C2": {"1": [800, 600], "2": [840, 600]}, "Y2": {"1": [325, 600], "2": [365, 600]}, "C15": {"1": [300, 600], "2": [260, 600]}, "C16": {"1": [410, 600], "2": [450, 600]}}, "bodies": {"U1": [290, 409.99999999999994, 880, 490.00000000000006], "Y1": [320, 279.5, 360, 320.5], "C13": [399.5, 241.5, 420.5, 258.5], "C14": [379.5, 331.5, 400.5, 348.5], "C11": [479.5, 291.5, 500.5, 308.5], "C12": [479.5, 351.5, 500.5, 368.5], "R1": [650, 295, 670, 305], "C17": [729.5, 291.5, 750.5, 308.5], "R2": [610, 335, 630, 345], "R3": [890, 295, 910, 305], "D1": [994.5, 291.5, 1015.5, 317.5], "J1": [1030, 445, 1050, 495], "J2": [1030, 575, 1050, 625], "C3": [159.5, 241.5, 180.5, 258.5], "C4": [159.5, 291.5, 180.5, 308.5], "C5": [159.5, 341.5, 180.5, 358.5], "C6": [159.5, 391.5, 180.5, 408.5], "C7": [159.5, 441.5, 180.5, 458.5], "C8": [159.5, 491.5, 180.5, 508.5], "C9": [159.5, 541.5, 180.5, 558.5], "C10": [159.5, 591.5, 180.5, 608.5], "U2": [625, 580, 695, 620], "C1": [519.5, 591.5, 540.5, 608.5], "C2": [809.5, 591.5, 830.5, 608.5], "Y2": [334.5, 592.5, 355.5, 607.5], "C15": [269.5, 591.5, 290.5, 608.5], "C16": [419.5, 591.5, 440.5, 608.5]}};
var TARGET = {"U1.1": "", "U1.2": "", "U1.3": "", "U1.4": "", "U1.5": "", "U1.6": "3V3", "U1.7": "", "U1.8": "XI32", "U1.9": "XO32", "U1.10": "GND", "U1.11": "3V3", "U1.12": "XI", "U1.13": "XO", "U1.14": "NRST", "U1.15": "", "U1.16": "", "U1.17": "", "U1.18": "", "U1.19": "3V3", "U1.20": "GND", "U1.21": "3V3", "U1.22": "3V3", "U1.23": "", "U1.24": "", "U1.25": "", "U1.26": "", "U1.27": "GND", "U1.28": "3V3", "U1.29": "", "U1.30": "", "U1.31": "", "U1.32": "", "U1.33": "", "U1.34": "", "U1.35": "", "U1.36": "", "U1.37": "", "U1.38": "", "U1.39": "", "U1.40": "", "U1.41": "", "U1.42": "", "U1.43": "", "U1.44": "", "U1.45": "", "U1.46": "", "U1.47": "", "U1.48": "", "U1.49": "VCAP1", "U1.50": "3V3", "U1.51": "", "U1.52": "", "U1.53": "", "U1.54": "", "U1.55": "", "U1.56": "", "U1.57": "", "U1.58": "", "U1.59": "", "U1.60": "", "U1.61": "", "U1.62": "", "U1.63": "", "U1.64": "", "U1.65": "", "U1.66": "", "U1.67": "", "U1.68": "", "U1.69": "", "U1.70": "", "U1.71": "", "U1.72": "SWIO", "U1.73": "VCAP2", "U1.74": "GND", "U1.75": "3V3", "U1.76": "SWCK", "U1.77": "", "U1.78": "", "U1.79": "", "U1.80": "", "U1.81": "", "U1.82": "", "U1.83": "", "U1.84": "", "U1.85": "", "U1.86": "", "U1.87": "", "U1.88": "", "U1.89": "", "U1.90": "", "U1.91": "", "U1.92": "", "U1.93": "", "U1.94": "BOOT0", "U1.95": "", "U1.96": "", "U1.97": "", "U1.98": "", "U1.99": "GND", "U1.100": "3V3", "C3.1": "3V3", "C3.2": "GND", "C4.1": "3V3", "C4.2": "GND", "C5.1": "3V3", "C5.2": "GND", "C6.1": "3V3", "C6.2": "GND", "C7.1": "3V3", "C7.2": "GND", "C8.1": "3V3", "C8.2": "GND", "C9.1": "3V3", "C9.2": "GND", "C10.1": "3V3", "C10.2": "GND", "C11.1": "VCAP1", "C11.2": "GND", "C12.1": "VCAP2", "C12.2": "GND", "C13.1": "XI", "C13.2": "GND", "C14.1": "XO", "C14.2": "GND", "C15.1": "XI32", "C15.2": "GND", "C16.1": "XO32", "C16.2": "GND", "C17.1": "NRST", "C17.2": "GND", "R1.1": "3V3", "R1.2": "NRST", "R2.1": "BOOT0", "R2.2": "GND", "R3.1": "3V3", "R3.2": "LED", "D1.1": "LED", "D1.2": "GND", "U2.1": "GND", "U2.2": "3V3", "U2.3": "5V", "U2.4": "3V3", "J1.1": "3V3", "J1.2": "SWIO", "J1.3": "SWCK", "J1.4": "GND", "J2.1": "5V", "J2.2": "GND", "J2.3": "3V3", "J2.4": "GND", "Y1.1": "XI", "Y1.2": "GND", "Y1.3": "XO", "Y1.4": "GND", "Y2.1": "XI32", "Y2.2": "XO32", "C1.1": "5V", "C1.2": "GND", "C2.1": "3V3", "C2.2": "GND"};
var out = { at: new Date().toISOString(), steps: [], errs: [], pinsMismatch: [], wireFails: [], flagFails: [], labelFails: [], checks: {}, drc: null, drcDetail: [], lint: null, net: null, png: null };
var PID = "3f0bb6039eb44691a6b7562224b2d398", SCH = "Schematic2", PAGE = "P1", PAGEID = "6f568a857b97b2da";
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
async function openPage() {
  try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {}
  try { await eda.dmt_EditorControl.activateDocument(PAGEID); } catch (e) {}
  try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
}
await openPage(); await sleep(1200);

// ---------- 1) clear page
var ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
for (var i = 0; i < ws0.length; i++) { try { await eda.sch_PrimitiveWire.delete(ws0[i].primitiveId); } catch (e) {} await sleep(55); }
await sleep(400);
var cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (var i = 0; i < cs0.length; i++) {
  var t0 = String(cs0[i].componentType || "");
  if (t0 === "part" || t0 === "netflag") { try { await eda.sch_PrimitiveComponent.delete(cs0[i].primitiveId); } catch (e) {} await sleep(90); }
}
await sleep(500);
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1200);
await openPage(); await sleep(3500);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(700);
var csx = (await eda.sch_PrimitiveComponent.getAll()) || [];
var wcx = (await eda.sch_PrimitiveWire.getAll()) || [];
out.afterClear = { parts: csx.filter(function (c) { return c.componentType === "part"; }).length, other: csx.filter(function (c) { return c.componentType !== "part" && c.componentType !== "sheet"; }).length, wires: wcx.length };
out.steps.push({ afterClear: out.afterClear });
if (out.afterClear.parts !== 0 || out.afterClear.wires !== 0) { out.errs.push("page not empty after clear"); return out; }

// ---------- 2) place parts
var placed = 0;
for (var p = 0; p < LAYOUT.parts.length; p++) {
  var pt = LAYOUT.parts[p];
  var dev = null;
  try { dev = await eda.lib_Device.getByLcscIds(pt.lcsc); } catch (e) {}
  if (!dev) { out.errs.push("noDev:" + pt.ref); continue; }
  var okAdd = false;
  for (var at = 0; at < 3 && !okAdd; at++) {
    try {
      var rr = await eda.sch_SourcePrimitiveComponent.add({ projectId: PID, schematicName: SCH, pageName: PAGE, libraryUuid: dev.libraryUuid, name: dev.name, x: pt.x, y: pt.y, designator: pt.ref, rotation: pt.rot });
      if (rr && rr.ok) { okAdd = true; placed++; } else out.errs.push("add:" + pt.ref);
    } catch (e) { out.errs.push("addEx:" + pt.ref + ":" + String(e && e.message || e).slice(0, 50)); await sleep(500); }
  }
  await sleep(70);
}
out.steps.push({ placed: placed });
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1200);
await openPage(); await sleep(3800);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(800);

// ---------- 3) read pins and compare with the plan
var cs1 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var partById = {}, idByRef = {};
for (var c = 0; c < cs1.length; c++) {
  if (String(cs1[c].componentType) !== "part") continue;
  partById[cs1[c].primitiveId] = cs1[c]; idByRef[String(cs1[c].designator)] = cs1[c].primitiveId;
}
out.partCount = Object.keys(idByRef).length;
for (var ref in LAYOUT.pins) {
  var pid = idByRef[ref];
  if (!pid) { out.pinsMismatch.push(ref + ":missing"); continue; }
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(pid)) || [];
  var exp = LAYOUT.pins[ref];
  if (ps.length !== Object.keys(exp).length) { out.pinsMismatch.push(ref + ":count " + ps.length + "/" + Object.keys(exp).length); continue; }
  for (var q = 0; q < ps.length; q++) {
    var pn = String(ps[q].pinNumber), e = exp[pn];
    if (!e) { out.pinsMismatch.push(ref + "." + pn + ":unexpected"); continue; }
    if (Math.abs(ps[q].x - e[0]) > 0.51 || Math.abs(ps[q].y - e[1]) > 0.51) out.pinsMismatch.push(ref + "." + pn + ":" + ps[q].x + "," + ps[q].y + "!=" + e[0] + "," + e[1]);
  }
}
out.steps.push({ pinMismatch: out.pinsMismatch.length });
if (out.pinsMismatch.length) return out;

// ---------- 4) wires (order matters: named main first, then branches that follow the net)
var wireIds = [];
for (var w = 0; w < LAYOUT.wires.length; w++) {
  var W = LAYOUT.wires[w], okW = false, lastErr = "";
  for (var at2 = 0; at2 < 4 && !okW; at2++) {
    try {
      var wr = W.net ? await eda.sch_PrimitiveWire.create(W.pts, W.net) : await eda.sch_PrimitiveWire.create(W.pts);
      wireIds.push({ i: w, id: wr && wr.getState_PrimitiveId ? wr.getState_PrimitiveId() : null, net: wr && wr.getState_Net ? wr.getState_Net() : null, want: W.net });
      okW = true;
    } catch (e) { lastErr = String(e && e.message || e).slice(0, 80); await sleep(700); }
  }
  if (!okW) out.wireFails.push({ i: w, net: W.net, why: W.why, err: lastErr });
  await sleep(220);
}
out.steps.push({ wires: wireIds.length, wireFails: out.wireFails.length });
await sleep(500);

// ---------- 5) GND flags
for (var f = 0; f < LAYOUT.flags.length; f++) {
  var fl = LAYOUT.flags[f], okF = false, le = "";
  for (var at3 = 0; at3 < 3 && !okF; at3++) {
    try { var rf = await eda.sch_SourcePrimitiveComponent.addNetFlag({ projectId: PID, schematicName: SCH, pageName: PAGE, type: "Ground", net: "GND", x: fl[0], y: fl[1], rotation: 180 }); if (rf && rf.ok) okF = true; else le = JSON.stringify(rf).slice(0, 60); } catch (e) { le = String(e && e.message || e).slice(0, 60); await sleep(500); }
  }
  if (!okF) out.flagFails.push({ i: f, xy: fl, err: le });
  await sleep(180);
}
out.steps.push({ flags: LAYOUT.flags.length - out.flagFails.length });
await sleep(400);

// ---------- 6) net labels at pins (addNetLabel auto-wire 30 outward)
for (var l = 0; l < LAYOUT.labels.length; l++) {
  var lb = LAYOUT.labels[l];
  var xy = LAYOUT.pins[lb.ref][lb.pin];
  var okL = false, le2 = "";
  for (var at4 = 0; at4 < 3 && !okL; at4++) {
    try { var lr = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId: PID, schematicName: SCH, pageName: PAGE, net: lb.net, x: xy[0], y: xy[1], rotation: 0 }); if (lr && lr.ok) okL = true; else le2 = JSON.stringify(lr).slice(0, 60); } catch (e) { le2 = String(e && e.message || e).slice(0, 60); await sleep(500); }
  }
  if (!okL) out.labelFails.push({ i: l, ref: lb.ref, pin: lb.pin, net: lb.net, err: le2 });
  await sleep(120);
}
out.steps.push({ labels: LAYOUT.labels.length - out.labelFails.length });
await sleep(500);

// ---------- 7) NC on unused U1 pins (target netlist says net == "")
var u1id = idByRef["U1"];
var attrsAll = (await eda.sch_PrimitiveAttribute.getAll()) || [];
var ncDone = 0, ncFail = 0, ncPins = [];
for (var a = 0; a < attrsAll.length; a++) {
  if (String(attrsAll[a].key) !== "Pin Number") continue;
  var par = String(attrsAll[a].parentPrimitiveId || ""), pv = String(attrsAll[a].value);
  if (par.indexOf(u1id) !== 0) continue;
  if (TARGET["U1." + pv]) continue;
  ncPins.push(pv);
  var okN = false;
  for (var at5 = 0; at5 < 3 && !okN; at5++) {
    try { var rn = await eda.sch_SourcePin.setNoConnect({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: u1id, pinId: par, noConnect: true }); if (rn && rn.ok) okN = true; } catch (e) {}
  }
  if (okN) ncDone++; else ncFail++;
  await sleep(8);
}
out.steps.push({ ncDone: ncDone, ncFail: ncFail, ncPins: ncPins });

// ---------- 8) attributes: Name=Value hidden, Value visible
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var attrDone = 0;
for (var p2 = 0; p2 < cs2.length; p2++) {
  var cc = cs2[p2]; if (String(cc.componentType) !== "part") continue;
  var at6 = (await eda.sch_PrimitiveAttribute.getAll(cc.primitiveId)) || [];
  var nameA = null, valA = null;
  for (var a2 = 0; a2 < at6.length; a2++) { var kk = String(at6[a2].key); if (kk === "Name") nameA = at6[a2]; if (kk === "Value") valA = at6[a2]; }
  if (nameA && valA && String(nameA.value) !== String(valA.value)) { try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { value: String(valA.value), valueVisible: false, keyVisible: false }); attrDone++; } catch (e) {} }
  else if (nameA) { try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { valueVisible: false, keyVisible: false }); } catch (e) {} }
  if (valA) { try { await eda.sch_PrimitiveAttribute.modify(valA.primitiveId, { valueVisible: true, keyVisible: false }); attrDone++; } catch (e) {} }
  await sleep(18);
}
out.steps.push({ attrDone: attrDone });

// ---------- 9) save -> close -> open -> wait -> verify
try { await eda.sch_Document.save(); } catch (e) {}
await sleep(900);
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1300);
await openPage(); await sleep(3800);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(900);

var cs3 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var partCnt = 0, flagCnt = 0;
for (var c3 = 0; c3 < cs3.length; c3++) { var t3 = String(cs3[c3].componentType || ""); if (t3 === "part") partCnt++; else if (t3 === "netflag") flagCnt++; }
var ws3 = (await eda.sch_PrimitiveWire.getAll()) || [];
var segCnt = 0; for (var s3 = 0; s3 < ws3.length; s3++) { var ln = ws3[s3].line || []; segCnt += Math.floor(ln.length / 4); }
out.checks.parts = partCnt; out.checks.wireGroups = ws3.length; out.checks.wireSegs = segCnt; out.checks.flags = flagCnt;

try { var dr = (await eda.sch_Drc.check(true, false, true)) || []; out.drc = dr.length; out.drcDetail = dr.slice(0, 40).map(function (x) { var n = (x.primitives || []).map(function (q) { return String(q.designator || q.name || "").slice(0, 28); }).join("|"); return String(x.rule || "") + ":" + n.slice(0, 120); }); } catch (e) { out.errs.push("drc:" + String(e && e.message || e).slice(0, 100)); }
try {
  var nl2 = JSON.parse(String(await eda.sch_Netlist.getNetlist("JLCEDA")));
  var net = {};
  for (var k in nl2.components) { var c0 = nl2.components[k], pr = c0.props || {}, dd = String(pr.Designator || ""); var pm = c0.pinInfoMap || {}, row = {}; for (var pn in pm) row[String(pm[pn].number)] = { name: String(pm[pn].name || ""), net: String(pm[pn].net || "") }; net[dd] = row; }
  out.net = net;
} catch (e) { out.errs.push("net:" + String(e && e.message || e).slice(0, 100)); }
try { var l = await edaEsbuildExportName.lintJSON(); var tot = 0; for (var z in (l.counts || {})) tot += l.counts[z]; out.lint = { total: tot, counts: l.counts, findings: (l.findings || []).slice(0, 40).map(function (f) { return f.rule + "|" + String(f.message || "").slice(0, 100); }) }; } catch (e) { out.errs.push("lint:" + String(e && e.message || e).slice(0, 100)); }
try { var pp2 = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1id)) || []; out.checks.u1NoConnect = pp2.filter(function (q) { return q.noConnected; }).length; } catch (e) {}
try {
  var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
  if (img && img.arrayBuffer) { var buf = await img.arrayBuffer(); out.pngSize = buf.byteLength; var by = new Uint8Array(buf); var s = ""; for (var z2 = 0; z2 < by.length; z2++) s += String.fromCharCode(by[z2]); out.png = btoa(s); }
} catch (e) {}
return out;
