"""Hand-transcribed oracle rows; no automated extraction of expected values."""
import json, os
from pathlib import Path
from copy import deepcopy
from decimal import Decimal
from source_check import verify_row

ROOT = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("EV1_TEST_DRIVE_PDF_DIR",Path.home()/".cache/electronics-oh-my/ev1-datasheets"))
MANIFEST_PATH=Path(os.environ.get("EV1_TEST_DRIVE_MANIFEST",ROOT.parent/"datasheets/manifest.json"))
MANIFEST = {Path(r["archive_path"]).name:r for r in json.loads(MANIFEST_PATH.read_text())["entries"]}
# Literal support, not assertions of system suitability.
ROWS = [
 ("drv8256.pdf",7,"VVM Supply voltage range for normal (DC) operation 4.5 48 V",[(0,"4.5"),(1,"48")]),
 ("drv8256.pdf",7,"VI Logic level input voltage 0 5.5 V",[(0,"0"),(1,"5.5")]),
 ("STSPIN820.pdf",6,"VS Supply voltage 7 - 45 V",[(0,"7"),(1,"45")]),
 ("STSPIN820.pdf",6,"VS Supply voltage - -0.3 to 48 V",[(0,"-0.3"),(1,"48")]),
 ("MC33926.pdf",6,"VPWR(SS) • Steady-state 5.0 — 28",[(0,"5.0"),(1,"28")]),
 ("MC33926.pdf",6,"VPWR(T) • Transient (t < 500 ms) — — 40",[(0,"500"),(1,"40")]),
 ("DDR-30-SPEC.PDF",2,"VOLTAGE RANGE Note.4 9 ~ 36Vdc 18 ~ 75Vdc",[(0,"9"),(1,"36")]),
 ("DDR-30-SPEC.PDF",2,"EFFICIENCY (Typ.) 85% 86% 87% 89% 86% 89% 90% 91%",[(0,"85")]),
 ("tps2660.pdf",7,"V(IN) Operating input voltage 4.2 60 V",[(0,"4.2"),(1,"60")]),
 ("tps2660.pdf",7,"V(OVC) Overvoltage clamp V(IN) > 42 V, TPS26602 only 36 37.5 40 V",[(1,"36"),(2,"37.5"),(3,"40")]),
 ("tcan1051hgv.pdf",8,"VCC 5-V Bus Supply Voltage Range 4.5 5.5",[(1,"4.5"),(2,"5.5")]),
 ("tcan1051hgv.pdf",8,"VIO I/O Level-Shifting Voltage Range 2.8 5.5",[(0,"2.8"),(1,"5.5")]),
 ("DR-RDN20-SPEC.PDF",1,"INPUT VOLTAGE RANGE 21 ~ 28V",[(0,"21"),(1,"28")]),
 ("DR-RDN20-SPEC.PDF",1,"OUTPUT CURRENT (max.) 20A",[(0,"20")]),
 ("R-78E-0.5.pdf",1,"Input Voltage Range nom. Vin = 24VDC 6VDC 24VDC 28VDC",[(1,"6"),(3,"28")]),
 ("R-78E-0.5.pdf",1,"Quiescent Current 1.5mA",[(0,"1.5")]),
]

def check(row, **override):
    name,page,quote,cells=row
    r=MANIFEST[name]
    params=dict(pdf=CACHE/r["archive_path"],expected_sha=r["sha256"],page=page,quote=quote,cells=cells)
    params.update(override)
    return verify_row(**params)

def main():
    matrix=dict(TP=0,TN=0,FP=0,FN=0)
    def trial(label,row,truth,**override):
        try: check(row,**override); predicted=True
        except ValueError as e: predicted=False; error=str(e)
        matrix[("T" if predicted==truth else "F")+("P" if predicted else "N")]+=1
        if predicted!=truth: print("MISMATCH",label,row[0],predicted,"" if predicted else error)
    for row in ROWS:
        trial("gold",row,True)
        i,v=row[3][0]
        trial("fabricated number",row,False,cells=[(i,str(Decimal(v)+Decimal("0.1234567")))])
        trial("invented row",row,False,quote=row[2]+" invented")
        trial("wrong document pin",row,False,expected_sha="0"*64)
        trial("wrong page",row,False,page=1 if row[1]!=1 else 2)
        trial("nonexistent cell",row,False,cells=[(999,v)])
        if len(row[3])>1 and row[3][0][1]!=row[3][1][1]:
            trial("swapped columns",row,False,cells=[(i,row[3][1][1])])
    print("MATRIX",matrix)
    # Semantic attacks that literal anchoring alone cannot disprove:
    for label,row,cells in [
      ("wrong DDR variant column",ROWS[6],[(2,"18"),(3,"75")]),
      ("stress presented as normal operation",ROWS[3],ROWS[3][3]),
      ("typical efficiency presented as guaranteed minimum",ROWS[7],ROWS[7][3]),
      ("transient maximum claimed as continuous",ROWS[5],[(1,"40")]),
    ]:
        try: check(row,cells=cells); print("SEMANTIC AMBIGUITY — literal gate accepts:",label)
        except Exception as e: print("SEMANTIC AMBIGUITY — blocked:",label,str(e))
    assert matrix["FP"] == matrix["FN"] == 0
    return matrix
if __name__=="__main__":
    main()
