"""Export the same RR strategy in all 23 hourly windows in one native local MT5 sweep."""
import csv
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MT5 = ROOT.parent / "MT5_Redgreen_tester"
sys.path.insert(0, str(MT5 / "python"))
from run_mt5_job import COMMON, INSTALL_DIR, compile_expert

RUN = ROOT / "outputs/holdout_20261205"
EXPERT = "PAHoldoutRRDecember"
SYMBOL = "MNQcontDTBNT20261205"
PREFIX = "pa_holdout_20261205_"


def main():
    source = MT5 / "mt5/experts/RR_r_MFE_buy-stop-entry.cs"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == "7509483ffa61581680347ef6bc5e812b46d0308e16551b82abb282faaaccd48c"
    expert = source.read_text(encoding="utf-8-sig")
    # The optimization input only selects the original window switches.
    # Leave OnTick, order handling, flattening and the trade/stats exporter intact.
    expert = expert.replace("int OnInit()\n{", """input int ExportHour = 1;
int OnInit()
{
   for(int i=0;i<ArraySize(windows);i++) windows[i]=false;
   if(ExportHour==1) { windows[1]=true; windows[2]=true; }
   else if(ExportHour==23) { windows[24]=true; windows[25]=true; }
   else windows[ExportHour+1]=true;
""")
    assert "input int ExportHour" in expert
    expert = expert.replace('g_runTag  = (RunTag == "" ? ActiveWindowLabel() : RunTag);',
                            'g_runTag = IntegerToString(ExportHour)+"-"+IntegerToString(ExportHour+1);')
    expert = expert.replace('g_runTag + "_" + DoubleToString', f'"{PREFIX}" + g_runTag + "_" + DoubleToString')
    (RUN / f"{EXPERT}.mq5").write_text(expert, encoding="utf-8")
    compile_expert(RUN, EXPERT)
    ini = RUN / "window_sweep.ini"
    ini.write_text(f"""[Tester]
Expert=CodexResearch\\{EXPERT}.ex5
Symbol={SYMBOL}
Period=M30
Optimization=1
Model=1
FromDate=2020.01.01
ToDate=2026.12.05
ForwardMode=0
Deposit=1000000
Currency=USD
Leverage=100
ExecutionMode=0
OptimizationCriterion=0
Visual=0
UseLocal=1
UseRemote=0
UseCloud=0
ShutdownTerminal=1
Report=pa_holdout_20261205_opt
ReplaceReport=1
[TesterInputs]
ExportHour=1||1||1||23||Y
RiskReward=1.0
Lots=1.0
Slippage=0
UseTradeWindow=true
UseFlattenEnd=true
UseCandleRangeFilter=false
[Experts]
Enabled=0
AllowLiveTrading=0
AllowDllImport=0
""", encoding="utf-16")
    subprocess.run([str(INSTALL_DIR / "terminal64.exe"), f"/config:{ini}"], check=True, timeout=1800)
    for hour in range(1,24):
        window = f"{hour}-{hour+1}"
        for folder, suffix in (("RR",""), ("RR_stats","_stats")):
            name = f"{window}_1.00{suffix}.csv"
            src = COMMON / (PREFIX + name)
            dest = RUN / "tape" / folder / window / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        with src.open(encoding="utf-16") as f:
            stats, = csv.DictReader(f, delimiter="\t")
        print(window, stats["trades"], stats["net_profit"], flush=True)


if __name__ == "__main__":
    main()
