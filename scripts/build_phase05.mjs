import fs from "node:fs/promises";
import path from "node:path";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const [input, output, previewDir] = process.argv.slice(2);
if (!input || !output) throw Error("用法：node build_phase05.mjs <基线CSV> <工作簿路径> [预览目录]");
const raw = await Workbook.fromCSV((await fs.readFile(input,"utf8")).replace(/^\uFEFF/,""), {sheetName:"CSV"});
const matrix = raw.worksheets.getItem("CSV").getUsedRange(true).values;
const columns = matrix.shift();
const records = matrix.map(row => Object.fromEntries(columns.map((key,i) => [key,row[i] ?? ""])));
const snapshots = records.filter(r=>r.profile==="eligible").sort((a,b)=>String(a.cutoff).localeCompare(String(b.cutoff)));
const reference = snapshots.find(r=>r.cutoff==="2018-04-01");
const backup = records.find(r=>r.cutoff==="2018-04-01" && r.profile==="backup");
if (snapshots.length!==6 || !reference || !backup) throw Error("历史基线缺少六个截点或备选组");
const verified = reference.source==="mysql_fact_verified";

const wb = Workbook.create();
const names=["01 Executive Summary","02 Data Baseline","03 Assumptions","04 Scenario Model","05 Sensitivity Analysis",
 "06 Break-even Analysis","07 Strategy Comparison","08 Experiment Design","09 Data Dictionary"];
const [summary, data, ass, model, sens, be, alt, exp, dict] = names.map(n=>wb.worksheets.add(n));
const dark="#233B50", light="#336B87", blue="#154E8A", green="#166743", pale="#E8F1F6", amber="#FFF2C6";
const fonts="Helvetica Neue";
const num="#,##0.00;(#,##0.00);0.00", money='"R$" #,##0.00;("R$" #,##0.00);"R$" 0.00', pct="0.00%;(0.00%);0.00%";
const whole="#,##0;(#,##0);0";
const cell=(s,a,v)=>{s.getRange(a).values=[[v]];};
const form=(s,a,f)=>{s.getRange(a).formulas=[[f]];s.getRange(a).format.font.color=f.includes("'!")&&s!==summary?green:dark;};
const ref=(sheet,a)=>"'" + sheet.name + "'!" + a;
const width=(s,c,w)=>{s.getRange(c+"2").format.columnWidth=w;};
const formats=(s,rs,f)=>{for(const r of rs) s.getRange(r).setNumberFormat(f);};
function setup(s,title,last="G",rows=55){
 s.showGridLines=false;
 const used=s.getRange("B2:"+last+rows);
 used.format.font={name:fonts,size:10,color:dark};
 used.format.verticalAlignment="center";
 used.format.rowHeight=14;
 s.getRange("A2").format.columnWidth=2.83203125;
 s.getRange("B2:"+last+"2").format.borders={bottom:{style:"thin",color:"#A9C5D4"}};
 cell(s,"B2",title);s.getRange("B2").format.font={name:fonts,size:14,bold:true,color:dark};
 s.getRange("B2").format.rowHeight=24;cell(s,"B3",s.name);
}
function header(s,range,labels){
 const x=s.getRange(range);
 x.values=[labels];x.format.fill="#F2F2F2";x.format.font.bold=true;
 x.format.horizontalAlignment="center";x.format.wrapText=true;x.format.rowHeight=30;
}
function section(s,row,title,end="E"){
 cell(s,"A"+row,"x");s.getRange("A"+row).format.font.color="#9BAFBB";
 cell(s,"B"+row,title);const x=s.getRange("B"+row+":"+end+row);
 x.format.fill=pale;x.format.font.bold=true;x.format.rowHeight=19;
}
function note(s,address,text){cell(s,address,text);s.getRange(address).format.font.italic=true;}
function editable(s,range){const r=s.getRange(range);r.format.fill=amber;r.format.font.color=blue;}
function bound(s,range,lo,hi){s.dataValidations.add({range,rule:{type:"decimal",operator:"between",formula1:lo,formula2:hi}});}
const scenarios=["悲观","中性","乐观"];
const cases={
 9:[.4,.6,.75], 10:[.02,.07,.12], 11:[.05,.10,.13], 12:[.55,.65,.75],
 13:[700,500,400], 14:[3,2,1.5], 15:[100,0,0],16:[.25,.10,.05],17:[.8,1,1.15]
};

setup(summary,"商家交易持续性的商业价值","K",37);
for(const [c,w] of Object.entries({B:30,C:16,D:16,E:16,F:4,G:16,H:16,I:16,J:16,K:12}))width(summary,c,w);
cell(summary,"B5","当前演示情景");cell(summary,"C5","中性");editable(summary,"C5");
summary.getRange("C5").format.horizontalAlignment="center";
summary.getRange("C5").dataValidation={rule:{type:"list",values:scenarios}};
cell(summary,"B6","历史基线核验");form(summary,"C6","="+ref(data,"C5"));
cell(summary,"B7","模型状态");form(summary,"C7","="+ref(model,"C8"));
section(summary,9,"三种演示情景比较","E");
header(summary,"B10:E10",["指标",...scenarios]);
const outputRows=[["预计覆盖商家",22],["增量交易商家",23],["增量商品 GMV",24],["情景增量收入",25],
 ["策略投入",28],["增量净贡献",29],["ROI",30]];
outputRows.forEach(([label,row],i)=>{
 cell(summary,"B"+(11+i),label);
 ["D","E","F"].forEach((src,j)=>form(summary,"CDE"[j]+(11+i),"="+ref(model,src+row)));
});
formats(summary,["C11:E12"],num);formats(summary,["C13:E16"],money);formats(summary,["C17:E17"],pct);
section(summary,20,"当前情景与投资门槛","E");
const activeSummary=[["预期覆盖商家",model,"C22"],["当前情景 ROI",model,"C30"],["盈亏平衡所需净提升",be,"C13"],["80% 功效所需 GMV 差（每商家）",exp,"C16"]];
activeSummary.forEach(([l,s,r],i)=>{cell(summary,"B"+(21+i),l);form(summary,"C"+(21+i),"="+ref(s,r));});
formats(summary,["C21"],num);formats(summary,["C22:C23"],pct);formats(summary,["C24"],money);
note(summary,"B27","演示参数未批准。试验效果和真实成本待确认。");
note(summary,"B28","金额为巴西雷亚尔（BRL），策略周期 90 日。");
cell(summary,"G23","情景");cell(summary,"H23","增量净贡献");
for(let j=0;j<3;j++){cell(summary,"G"+(24+j),scenarios[j]);form(summary,"H"+(24+j),"="+("CDE"[j])+"16");}
const chart=summary.charts.add("bar",summary.getRange("G23:H26"));
chart.title="三种情景增量净贡献（BRL）";
chart.titleTextStyle.typeface=fonts;chart.titleTextStyle.fontSize=12;chart.hasLegend=false;
chart.series.items[0].fill=light;
chart.xAxis={textStyle:{typeface:fonts,fontSize:10}};
chart.yAxis={numberFormatCode:"#,##0",numberFormatSourceLinked:false,textStyle:{typeface:fonts,fontSize:10}};
chart.setPosition("G9","L22");

setup(data,"历史截点及自然交易基线","L",55);
for(const [c,w] of Object.entries({B:28,C:18,D:14,E:16,F:16,G:16,H:16,I:16,J:16,K:16,L:25}))width(data,c,w);
cell(data,"B5","来源核验状态");cell(data,"C5",verified?"事实表 SQL 已核验":"CSV 复算，待事实表 SQL 核验");
const stamp=(iso)=>Date.parse(iso+"T00:00:00Z")/86400000+25569;
cell(data,"B6","主模型截点");cell(data,"C6",stamp(reference.cutoff));formats(data,["C6"],"yyyy-mm-dd");
note(data,"B7","定义：最近一笔已知送达订单的下单日距截点至少 29 天。来源 S05_BASELINE / 本地交叉复算。");
header(data,"B9:D9",["主模型输入（90 日）","历史值","说明"]);
const dataKey=[
 ["符合资格商家","sellers","截点可识别的历史样本，含后续零交易"],
 ["自然交易率","natural_rate","未来90日内有有效交易商家占比"],
 ["发生交易的条件平均 GMV","mean_future_gmv_if_active","历史条件均值，策略新增商家金额需单独检验"],
 ["户均 GMV（含零交易）","mean_future_gmv_all","ITT 历史规划基线"],
 ["户均 GMV 的样本标准差","future_sd","含零交易"],
 ["发生交易的条件平均订单数","mean_future_orders_if_active","商家–订单数"],
 ["发生交易商家数","trading_sellers","Wilson 区间见下"],
 ["送达成熟度排除订单数","excluded_maturity","商家–订单记录"],
];
dataKey.forEach(([label,key,comment],i)=>{cell(data,"B"+(10+i),label);cell(data,"C"+(10+i),Number(reference[key]));cell(data,"D"+(10+i),comment);});
formats(data,["C10","C16:C17"],whole);formats(data,["C11"],pct);formats(data,["C12:C14"],money);formats(data,["C15"],num);
section(data,20,"六个截点稳定性","L");
header(data,"B21:L21",["截点","资格数","交易商家","自然交易率","95% 下限","95% 上限","条件订单","条件 GMV","户均 GMV","样本 SD","送达成熟排除"]);
snapshots.forEach((r,i)=>{
 data.getRange("B"+(22+i)+":L"+(22+i)).values=[[stamp(r.cutoff),...["sellers","trading_sellers","natural_rate","wilson_lo","wilson_hi",
 "mean_future_orders_if_active","mean_future_gmv_if_active","mean_future_gmv_all","future_sd","excluded_maturity"].map(k=>Number(r[k]))]];
});
formats(data,["B22:B27"],"yyyy-mm-dd");formats(data,["E22:G27"],pct);formats(data,["I22:K27"],money);formats(data,["H22:H27"],num);
section(data,30,"主截点各风险组（后续 GMV 分位含零）","L");
header(data,"B31:L31",["交易间隔","商家数","自然交易率","90日历史户均订单","90日历史户均 GMV","P25 GMV","P50 GMV","P75 GMV","P90 GMV","P95 GMV","历史户均交易年龄（日）"]);
records.filter(r=>r.cutoff===reference.cutoff&&r.profile==="risk").sort((a,b)=>a.segment.localeCompare(b.segment)).forEach((r,i)=>{
 const n=Number(r.sellers);
 data.getRange("B"+(32+i)+":L"+(32+i)).values=[[["1–10天","11–28天","29–71天","72天及以上"][i],n,Number(r.natural_rate),
 Number(r.hist_orders90)/n,Number(r.hist_gmv90)/n,...["future_p25","future_p50","future_p75","future_p90","future_p95"].map(k=>Number(r[k])),Number(r.age_days_sum)/n]];
});
formats(data,["D32:D35"],pct);formats(data,["E32:E35","L32:L35"],num);formats(data,["F32:K35"],money);
note(data,"B38","商家可能跨截点重复出现。各截点分别报告，覆盖人数仅引用主截点，不能相加。");
note(data,"B39","后续下单窗口是截点起 90 日，再留 30 日供送达成熟。历史交易受源采集左截断限制。");
data.freezePanes.freezeRows(9);

setup(ass,"演示假设与输入校验","G",32);
for(const [c,w] of Object.entries({B:37,C:16,D:16,E:16,F:16,G:60}))width(ass,c,w);
cell(ass,"B5","当前演示情景");form(ass,"C5","="+ref(summary,"C5"));form(ass,"D5",'=MATCH(C5,D8:F8,0)');
ass.getRange("C5").format.horizontalAlignment="center";
note(ass,"B6","参数用于比较低转化高成本与较高转化低成本情形，均未获批准。");
header(ass,"B8:G8",["编辑假设","当前假设",...scenarios,"设定依据"]);
const drivers=[
 ["策略覆盖率","低覆盖到较高覆盖，代表候选运营能力"],
 ["交易概率净提升（百分点）","绝对概率增量，用较小、中等和较大效果演示"],
 ["商业化费率","演示费率，与实际合同费率分开"],
 ["收入贡献利润率","已包含收入相关可变成本"],
 ["固定投入（BRL）","从较高到较低的演示固定开支"],
 ["单位运营成本（BRL/商家）","人工与触达成本的演示范围"],
 ["其他策略成本（BRL）","仅计未含于固定或单位成本的项目"],
 ["交易替代比例","越高意味着更大一部分交易转移自原有交易"],
 ["条件 GMV 倍率","倍率作用于历史活跃商家金额，检验新增对象差异"]
];
drivers.forEach(([l,why],i)=>{
 const r=9+i;
 cell(ass,"B"+r,l);cell(ass,"G"+r,why);
 ass.getRange("D"+r+":F"+r).values=[cases[r]];
 form(ass,"C"+r,"=CHOOSE($D$5,D"+r+",E"+r+",F"+r+")");
 editable(ass,"D"+r+":F"+r);
 bound(ass,"D"+r+":F"+r,0,[13,14,15,17].includes(r)?1e9:1);
});
formats(ass,["C9:F12","C16:F16"],pct);formats(ass,["C13:F15"],money);formats(ass,["C17:F17"],num);
cell(ass,"B19","目标 ROI");cell(ass,"C19",.20);editable(ass,"C19");bound(ass,"C19",0,100);formats(ass,["C19"],pct);
cell(ass,"B20","历史自然交易率");form(ass,"C20","="+ref(data,"C11"));formats(ass,["C20"],pct);
cell(ass,"B22","输入状态");
for(const c of "DEF")form(ass,c+"22",'=IF(COUNT('+c+'9:'+c+'17)<>9,"缺少数值",IF(OR(MIN('+c+'9:'+c+'17)<0,'+c+'9>1,'+c+'10+$C$20>1,'+c+'11>1,'+c+'12>1,'+c+'16>1),"超范围","有效"))');
form(ass,"C22","=CHOOSE($D$5,D22,E22,F22)");
ass.getRange("C22:F22").conditionalFormats.add("containsText",{text:"超范围",format:{fill:"#FCE4E4"}});
ass.getRange("C22:F22").conditionalFormats.add("containsText",{text:"缺少",format:{fill:"#FCE4E4"}});
note(ass,"B24","提升按百分点输入。基准概率与提升之和不得超过 100%。");

setup(model,"增量贡献与投资回报","F",48);
for(const [c,w] of Object.entries({B:43,C:18,D:18,E:18,F:18}))width(model,c,w);
header(model,"B7:F7",["90 日模型（BRL）","当前情景",...scenarios]);
form(model,"C5","="+ref(summary,"C5"));
cell(model,"B8","输入状态");
cell(model,"B9","符合资格商家");cell(model,"B10","自然交易率");cell(model,"B11","历史条件平均 GMV");
drivers.forEach(([l],i)=>cell(model,"B"+(12+i),l));
const labels={
 21:"调整后新增商家条件 GMV",22:"预期覆盖商家",23:"增量交易商家",24:"扣除交易替代后的增量 GMV",
 25:"情景增量收入",26:"收入相关增量可变成本",27:"策略前增量贡献",28:"策略投入",
 29:"增量净贡献",30:"ROI",31:"情景下交易概率"
};
for(const [r,l] of Object.entries(labels))cell(model,"B"+r,l);
const modelCalculations=(c)=>({
 21:c+"11*"+c+"20",22:c+"9*"+c+"12",23:c+"22*"+c+"13",24:c+"23*"+c+"21*(1-"+c+"19)",
 25:c+"24*"+c+"14",26:c+"25*(1-"+c+"15)",27:c+"25-"+c+"26",
 28:c+"16+"+c+"22*"+c+"17+"+c+"18",29:c+"27-"+c+"28",
 30:'IFERROR('+c+'29/'+c+'28,"n.a.")',31:c+"10+"+c+"13"
});
for(const c of "CDEF"){
 form(model,c+"8","="+ref(ass,c+"22"));
 [10,11,12].forEach((r,i)=>form(model,c+(9+i),"="+ref(data,"C"+r)));
 for(let i=0;i<9;i++) form(model,c+(12+i),"="+ref(ass,c+(9+i)));
 for(const [r,calc] of Object.entries(modelCalculations(c)))form(model,c+r,'=IF('+c+'8<>"有效","",'+calc+')');
}
formats(model,["C9:F9"],whole);formats(model,["C10:F10","C12:F15","C19:F19","C30:F31"],pct);
formats(model,["C11:F11","C16:F18","C21:F21","C24:F29"],money);formats(model,["C20:F20","C22:F23"],num);
model.getRange("B29:F30").format.fill=pale;model.getRange("B29:F30").format.font.bold=true;
section(model,34,"未来随机试验的直接效果","F");
cell(model,"B36","实验组户均 GMV（含零）");cell(model,"B37","对照组户均 GMV（含零）");
editable(model,"C36:C37");bound(model,"C36:C37",0,1e9);
cell(model,"B38","实验口径户均差");form(model,"C38",'=IF(COUNT(C36:C37)=2,C36-C37,"")');
cell(model,"B39","直接效果增量 GMV");form(model,"C39",'=IF(AND(COUNT(C38)=1,COUNT(C22)=1),C38*C22,"")');
cell(model,"B40","与概率路径的金额差");form(model,"C40",'=IF(COUNT(C39,C24)=2,C39-C24,"")');
formats(model,["C36:C40"],money);note(model,"B42","等待 ITT 试验结果。覆盖数量沿用本策略计划。");
note(model,"B43","直接效果保留实验口径。跨对象交易替代须另用试验设计量化。");

setup(be,"盈亏平衡与投入边界","D",30);
width(be,"B",48);width(be,"C",24);width(be,"D",75);
form(be,"C5","="+ref(summary,"C5"));cell(be,"B5","当前演示情景");
const thresholds={
 7:["覆盖数",ref(model,"C22")],8:["最大可行概率提升","1-"+ref(data,"C11")],
 9:["实际演示投入",ref(model,"C28")],
 10:["每一整单位净提升的策略前贡献","C7*"+ref(model,"C21")+"*(1-"+ref(model,"C19")+")*"+ref(model,"C14")+"*"+ref(model,"C15")],
 11:["演示策略前贡献",ref(model,"C27")],12:["目标 ROI",'IF(COUNT('+ref(ass,"C19")+')=1,'+ref(ass,"C19")+',"")'],
 13:["ROI=0 所需最低净提升",'IF(OR(C9<=0,C10<=0),"n.a.",C9/C10)'],
 14:["目标 ROI 所需绝对净提升",'IF(OR(C9<=0,C10<=0,COUNT(C12)<>1,C12<0),"n.a.",(1+C12)*C9/C10)'],
 15:["目标 ROI 所需策略前贡献",'IF(OR(C9<=0,COUNT(C12)<>1,C12<0),"n.a.",(1+C12)*C9)'],
 16:["ROI=0 每位最高运营成本",'IF(C7<=0,"n.a.",(C11-'+ref(model,"C16")+'-'+ref(model,"C18")+')/C7)'],
 17:["ROI=0 最高固定投入","C11-C7*"+ref(model,"C17")+"-"+ref(model,"C18")],
 18:["盈亏平衡可行性",'IF(C9=0,"零投入，ROI 未定义",IF(C10<=0,"贡献为零，无可行提升",IF(C13>C8,"所需提升突破概率上界","在概率上界内")))'],
 19:["目标 ROI 可行性",'IF(C14="n.a.","不适用",IF(C14>C8,"所需提升突破概率上界","在概率上界内"))'],
 20:["目标 ROI 每位最高运营成本",'IF(OR(C7<=0,COUNT(C12)<>1,C12<0),"n.a.",(C11/(1+C12)-'+ref(model,"C16")+'-'+ref(model,"C18")+')/C7)'],
 21:["目标 ROI 最高固定投入",'IF(OR(COUNT(C12)<>1,C12<0),"n.a.",C11/(1+C12)-C7*'+ref(model,"C17")+'-'+ref(model,"C18")+')']
};
for(const [r,[label,expr]] of Object.entries(thresholds)){
 cell(be,"B"+r,label);
 form(be,"C"+r,Number(r)<10||Number(r)===11||Number(r)===12?"="+expr:'=IF('+ref(model,"C8")+'<>"有效","",'+expr+')');
}
formats(be,["C7"],num);formats(be,["C8","C12:C14"],pct);formats(be,["C9:C11","C15:C17","C20:C21"],money);
note(be,"B23","成本上限为负表示既有成本结构下不可行。");
note(be,"B24","线性公式采用固定条件 GMV 与单位成本。覆盖扩张可能改变边际效果与成本。");

setup(sens,"关键假设对 ROI 的影响","L",54);
for(const [c,w] of Object.entries({B:31,C:15,D:14,E:14,F:14,G:14,H:14,I:4,J:26,K:17,L:18}))width(sens,c,w);
cell(sens,"B5","当前演示情景");form(sens,"C5","="+ref(summary,"C5"));
cell(sens,"B6","当前模型 ROI");form(sens,"C6","="+ref(model,"C30"));formats(sens,["C6"],pct);
function sensitivity(row,title,first,second,expression,hFmt,vFmt,dx){
 section(sens,row-3,title,"H");
 header(sens,"J"+(row-1)+":K"+(row-1),["试算变量","当前数值"]);
 cell(sens,"J"+row,first[0]);form(sens,"K"+row,"="+first[1]);
 cell(sens,"J"+(row+1),second[0]);form(sens,"K"+(row+1),"="+second[1]);
 form(sens,"C"+row,"="+expression("K"+row,"K"+(row+1)));
 for(let i=0;i<5;i++){
   form(sens,"DEFGH"[i]+row,"=K"+row+"*"+dx[i]);
   form(sens,"C"+(row+1+i),"=K"+(row+1)+"*"+dx[i]);
 }
 const r="C"+row+":H"+(row+5);
 sens.dataTables.add(r,{rowInput:"K"+row,columnInput:"K"+(row+1)});
 formats(sens,["D"+row+":H"+row,"K"+row],hFmt);
 formats(sens,["C"+(row+1)+":C"+(row+5),"K"+(row+1)],vFmt);
 formats(sens,["C"+row,"D"+(row+1)+":H"+(row+5)],pct);
 sens.getRange("D"+(row+1)+":H"+(row+5)).conditionalFormats.add("colorScale",{colors:["#F2C9C6","#FFFFFF","#BDDCCF"]});
 sens.getRange("F"+(row+3)).format.font.bold=true;
}
const m=(a)=>ref(model,"C"+a);
const investment=(unit)=>m(16)+"+"+m(22)+"*"+unit+"+"+m(18);
const roi=(lift,fee,unit,sub,conditional)=>{
 const cost="("+investment(unit)+")";
 return 'IF(OR('+m(8)+'<>"有效",'+lift+'+'+m(10)+'>1,'+fee+'>1,'+sub+'>1,'+cost+'<=0),"n.a.",('
   +m(22)+'*'+lift+'*'+conditional+'*(1-'+sub+')*'+fee+'*'+m(15)+'-'+cost+')/'+cost+')';
};
const offsets=[.5,.75,1,1.25,1.5];
sensitivity(11,"商业化费率 × 交易概率净提升",["费率",m(14)],["净提升",m(13)],
 (x,y)=>roi(y,x,m(17),m(19),m(21)),pct,pct,offsets);
sensitivity(24,"单位运营成本 × 交易概率净提升",["单位成本",m(17)],["净提升",m(13)],
 (x,y)=>roi(y,m(14),x,m(19),m(21)),money,pct,offsets);
sensitivity(37,"条件 GMV × 交易替代比例",["条件 GMV",m(21)],["替代比例",m(19)],
 (x,y)=>roi(m(13),m(14),m(17),y,x),money,pct,offsets);
note(sens,"B45","网格中央与当前情景一致。超出概率或费率上界与零投入显示 n.a.。");

setup(alt,"备选策略：持续交易商家经营产出改善","D",30);
width(alt,"B",48);width(alt,"C",22);width(alt,"D",78);
note(alt,"B5","用同一主截点的前置历史识别。最近60日订单少于之前60日、之前60日至少3单，已观察年龄至少120日。");
const backupRows=[
 ["前置候选商家","sellers"],["后续自然交易比例","natural_rate"],
 ["后续发生交易商家条件订单数","mean_future_orders_if_active"],
 ["后续发生交易商家条件 GMV","mean_future_gmv_if_active"],
 ["后续户均 GMV（含零）","mean_future_gmv_all"]
];
backupRows.forEach(([l,k],i)=>{cell(alt,"B"+(8+i),l);cell(alt,"C"+(8+i),Number(backup[k]));});
formats(alt,["C9"],pct);formats(alt,["C11:C12"],money);formats(alt,["C10"],num);
section(alt,15,"交易量改善简化情景","D");
const altLabels=["假设覆盖率","每覆盖商家增加的订单数","条件平均商品金额（每单）","演示增量 GMV","总策略成本（待确认）",
 "替代解释与验证"];
altLabels.forEach((l,i)=>cell(alt,"B"+(17+i),l));
cell(alt,"C17",.4);cell(alt,"C18",1);editable(alt,"C17:C18");bound(alt,"C17",0,1);bound(alt,"C18",0,1e6);
form(alt,"C19",'=IF(C10>0,C11/C10,"n.a.")');
form(alt,"C20",'=IF(AND(COUNT(C17:C19)=3,C17>=0,C17<=1,C18>=0),C8*C17*C18*C19,"")');
editable(alt,"C21");bound(alt,"C21",0,1e9);formats(alt,["C17"],pct);formats(alt,["C19:C21"],money);
note(alt,"C22","需排除自然回弹、品类组合及季节性。由实际对照验证订单增量和成本。");

setup(exp,"90 日随机试验与统计功效","E",45);
for(const [c,w] of Object.entries({B:49,C:22,D:72,E:10}))width(exp,c,w);
note(exp,"B5","双侧显著性 5%，目标功效 80%，分层随机，1:1。样本量是历史方差下的规划近似。");
const trial={
 7:["主截点符合资格商家",ref(data,"C10")],8:["历史户均 GMV（含零）",ref(data,"C13")],
 9:["历史户均 GMV 样本 SD",ref(data,"C14")],10:["自然交易率",ref(data,"C11")],
 11:["试验可招募比例（演示）",1],12:["目标 GMV 差（BRL/商家，演示）",100],
 13:["目标交易率绝对提升（演示）",.05],
 14:["系统可分配每组商家", 'IF(OR(COUNT(C11)<>1,C11<0,C11>1),"n.a.",INT(C7*C11/2))'],
 15:["GMV 主指标所需每组样本",'IF(OR(C9<=0,COUNT(C12)<>1,C12<=0),"n.a.",ROUNDUP(2*C9^2*(1.959963985+0.841621234)^2/C12^2,0))'],
 16:["容量下可检测 GMV 差",'IF(OR(COUNT(C14)<>1,C14<2,C9<=0),"n.a.",(1.959963985+0.841621234)*C9*SQRT(2/C14))'],
 17:["对照与目标概率的均值","C10+C13/2"],
 18:["比例次指标所需每组样本",'IF(OR(COUNT(C13)<>1,C13<=0,C10+C13>1),"n.a.",ROUNDUP((1.959963985*SQRT(2*C17*(1-C17))+0.841621234*SQRT(C10*(1-C10)+(C10+C13)*(1-C10-C13)))^2/C13^2,0))'],
 19:["GMV 功效可行性",'IF(COUNT(C14:C15)<>2,"待补输入",IF(C14<C15,"可招募样本不足","名义样本量足够"))'],
 20:["交易率功效可行性",'IF(COUNT(C14,C18)<>2,"待补输入",IF(C14<C18,"可招募样本不足","名义样本量足够"))'],
 21:["容量下交易率 MDE 近似",'IF(OR(COUNT(C14)<>1,C14<2),"n.a.",(1.959963985+0.841621234)*SQRT(2*C10*(1-C10)/C14))']
};
for(const [r,[label,value]] of Object.entries(trial)){
 cell(exp,"B"+r,label);
 if(typeof value==="number") {cell(exp,"C"+r,value);editable(exp,"C"+r);bound(exp,"C"+r,0,r==="12"?1e9:1);}
 else form(exp,"C"+r,"="+value);
}
formats(exp,["C8:C9","C12","C16"],money);formats(exp,["C10:C11","C13","C17","C21"],pct);
formats(exp,["C7","C14:C15","C18"],whole);
section(exp,24,"执行与判定规则","D");
[
 ["入组与随机化","仅在决策时点入组。按历史间隔、GMV、频次分层，必要时加主要品类。"],
 ["两组定义","商家为随机化单位。对照常规运营，实验组分层触达或工具支持。"],
 ["主指标","90 日户均有效订单商品 GMV。ITT 含未响应、无交易商家。"],
 ["次指标与护栏","自然交易率、商家–订单数、活跃。并查运营成本、取消与履约、替代。"],
 ["观察与成熟","以入组日为起点看 90 日下单。窗口结束后等 30 日再锁定送达口径。"],
 ["估计与区间","按分层计算均值差与 95% 区间。GMV 偏态较高，预注册分层稳健标准误或随机化检验。"],
 ["干扰与成本","跟踪同品类替代和串组。覆盖资源、费率与成本由真实经营方确认。"],
 ["功效限制","用含零历史方差作规划，若容量不足，调整 MDE、招募范围或将试点定位为可行性验证。"]
].forEach(([l,text],i)=>{cell(exp,"B"+(26+i),l);cell(exp,"C"+(26+i),text);});

setup(dict,"字段口径与审阅检查","D",40);
width(dict,"B",35);width(dict,"C",50);width(dict,"D",70);
header(dict,"B5:D5",["字段或方法","定义","证据与限制"]);
[
 ["历史可观测送达","实际送达时间早于截点且不早于下单","来自事实表日期。代理历史可见性，公开数据无系统写入时间"],
 ["决策截点","2017-11 至 2018-04 各月初","主截点 2018-04-01，其余检验稳定性"],
 ["后续有效交易","截点起 90 日内下单，送达成熟上限为截点后 120 日","截点固定，户均包含零交易，年龄存在左截断"],
 ["主要品类","历史90日可观测送达明细的最高商品金额类目","按葡语代码确定性排序，未知类保留"],
 ["增量交易概率","相对对照组的绝对百分点净提升","场景输入，策略因果效应待随机试验"],
 ["条件 GMV","历史发生交易商家的90日均值乘候选倍率","边际新交易商家可能金额不同，需验证"],
 ["交易替代","原有交易被转移的情景比例","概率路径扣除，直接效果路径保留实验估计"],
 ["贡献利润率","增量收入扣除有关收入的可变成本后的比例","策略固定和单位运营成本另扣一次"],
 ["敏感性","三张双变量 What-If 表","表中心与当前情景对应，取数不变"],
 ["Power BI 数据","截点 × 分组 × 风险档或品类的数据行","基线CSV，禁止将重叠截点人数直接相加"]
].forEach((row,i)=>dict.getRange("B"+(6+i)+":D"+(6+i)).values=[row]);
section(dict,18,"公式对账","D");
cell(dict,"B20","概率路径的增量 GMV 残差");form(dict,"C20","="+m(24)+"-"+m(23)+"*"+m(21)+"*(1-"+m(19)+")");
cell(dict,"B21","净贡献桥接残差");form(dict,"C21","="+m(29)+"-("+m(25)+"-"+m(26)+"-"+m(28)+")");
formats(dict,["C20:C21"],num);

wb.recalculate();
const snap={
 scenarios:model.getRange("C22:F31").values,
 breakEven:be.getRange("C7:C21").values,
 experiment:exp.getRange("C7:C21").values,
 sensitivityCenters:["F14","F27","F40"].map(a=>sens.getRange(a).values[0][0]),
 audit:dict.getRange("C20:C21").values
};
const close=(a,b)=>typeof a==="number"&&Math.abs(a-b)<1e-6*Math.max(1,Math.abs(b));
const p0=Number(reference.natural_rate),cnt=Number(reference.sellers), cond=Number(reference.mean_future_gmv_if_active);
const estimate=j=>{
 const [coverage,lift,fee,margin,fixed,unit,extra,sub,scale]=Object.values(cases).map(x=>x[j]);
 const covered=cnt*coverage, g=covered*lift*cond*scale*(1-sub);
 const cost=fixed+covered*unit+extra, net=g*fee*margin-cost;
 return [covered,g,cost,net,net/cost, p0+lift];
};
for(let j=0;j<3;j++){
 const want=estimate(j);
 [0,2,6,7,8,9].forEach((row,k)=>{
   if(!close(snap.scenarios[row][j+1],want[k])) throw Error("情景核验未通过 "+JSON.stringify(snap));
 });
}
if(!snap.sensitivityCenters.every(x=>close(x,estimate(1)[4]))) throw Error("敏感性中心不匹配 "+JSON.stringify(snap.sensitivityCenters));
if(!snap.audit.flat().every(x=>close(x,0))) throw Error("价值桥接校验差异");
const readCell=(ws,a)=>ws.getRange(a).values[0][0];
function checkEditedScenario(){
 cell(summary,"C5","悲观");wb.recalculate();
 if(!close(readCell(model,"C30"),estimate(0)[4])||!close(readCell(summary,"C22"),estimate(0)[4])) throw Error("Selector");
 cell(ass,"E10",null);wb.recalculate();
 if(!close(readCell(model,"C30"),estimate(0)[4])) throw Error("Unselected input");
 cell(summary,"C5","中性");wb.recalculate();
 if(readCell(model,"C8")!=="缺少数值" || readCell(model,"C30")!=="") throw Error("Required input");
 cell(ass,"E10",0);wb.recalculate();
 if(!close(readCell(model,"C30"),-1)) throw Error("Zero uplift");
 cell(ass,"E10",.9);wb.recalculate();
 if(readCell(model,"C8")!=="超范围" || readCell(model,"C30")!=="") throw Error("Probability cap");
 cell(ass,"E10",cases[10][1]);wb.recalculate();
 const gridCorner=readCell(sens,"D12");
 cell(ass,"E10",cases[10][1]*.5);cell(ass,"E11",cases[11][1]*.5);wb.recalculate();
 if(!close(readCell(model,"C30"),gridCorner)) throw Error("Sensitivity off-center");
 cell(ass,"E10",cases[10][1]);cell(ass,"E11",cases[11][1]);wb.recalculate();
 for(const r of [13,14,15]) cell(ass,"E"+r,0);
 wb.recalculate();
 if(readCell(model,"C30")!=="n.a.") throw Error("Zero spend");
 for(const r of [13,14,15]) cell(ass,"E"+r,cases[r][1]);
 wb.recalculate();
 if(!close(readCell(model,"C30"),estimate(1)[4])) throw Error("Restore");
}
checkEditedScenario();
await fs.mkdir(path.dirname(output),{recursive:true});
const blob=await SpreadsheetFile.exportXlsx(wb);
await blob.save(output);
await fs.writeFile(output.replace(/\.xlsx$/i,".checks.json"),JSON.stringify(snap,null,2));
if(previewDir){
 await fs.mkdir(previewDir,{recursive:true});
 const ranges=["A1:L30","A1:L39","A1:G25","A1:F43","A1:L45","A1:D24","A1:D23","A1:E34","A1:D22"];
 for(let i=0;i<names.length;i++){
   const preview=await wb.render({sheetName:names[i],range:ranges[i],scale:1,format:"png"});
   await fs.writeFile(path.join(previewDir,(i+1)+".png"),new Uint8Array(await preview.arrayBuffer()));
 }
}
console.log(JSON.stringify({source:reference.source,cutoff:reference.cutoff,value:snap.scenarios,breakEven:snap.breakEven,experiment:snap.experiment}));
