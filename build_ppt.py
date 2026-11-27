import copy, sys
from pptx import Presentation
from pptx.util import Pt, Emu
SRC="/mnt/user-data/attachments/86b91bb7-0ffd-5e79-9158-32aada9036ba/a3254372-002_DBMS_Project_Presentation_Template.pptx"
R="/home/claude/PowerGrid_Project/"
OUT=R+"docs/PowerGrid_DBMS_Project_Presentation.pptx"
NAME, REG = "[Your Name]", "[Reg. No.]"
p=Presentation(SRC); S=p.slides
def shp(s,sid):
    return next(x for x in s.shapes if x.shape_id==sid and not (x.has_table and False))
def settext(para,text,size=None):
    rs=para.runs; rs[0].text=text
    for r in rs[1:]: r._r.getparent().remove(r._r)
    if size: rs[0].font.size=Pt(size)
def setlines(sh,lines,size=None):
    """lines: list of str or (label,value). Reuses existing paragraphs, clones last one if more are needed."""
    tf=sh.text_frame; paras=tf.paragraphs
    while len(paras)<len(lines):
        tf._txBody.append(copy.deepcopy(paras[-1]._p)); paras=tf.paragraphs
    for para in paras[len(lines):]: para._p.getparent().remove(para._p)
    for para,l in zip(tf.paragraphs,lines):
        if isinstance(l,tuple) and len(para.runs)<2:
            l=l[0]+l[1]
        if isinstance(l,tuple):
            para.runs[0].text=l[0]; para.runs[1].text=l[1]
            for r in para.runs[2:]: r._r.getparent().remove(r._r)
            if size:
                for r in para.runs: r.font.size=Pt(size)
        else:
            if not para.runs: para.add_run()
            settext(para,l,size)
def replace_pic(s,sid,img):
    sh=shp(s,sid); l,t,w,h=sh.left,sh.top,sh.width,sh.height
    sh._element.getparent().remove(sh._element)
    from PIL import Image
    iw,ih=Image.open(img).size
    sc=min(w/iw,h/ih); nw,nh=int(iw*sc),int(ih*sc)
    s.shapes.add_picture(img,l+(w-nw)//2,t+(h-nh)//2,nw,nh)
def table(s,sid): return next(x for x in s.shapes if x.shape_id==sid and x.has_table).table
def cell_set(c,text,size=None,italic=False,bold=None):
    para=c.text_frame.paragraphs[0]
    if not para.runs: para.add_run()
    settext(para,text,size); para.runs[0].font.italic=italic
    if bold is not None: para.runs[0].font.bold=bold
def fill_table(tb,rows,size,rowh=None,reset=True):
    trs=tb._tbl.tr_lst
    if reset:
        new=copy.deepcopy(trs[-1]); tb._tbl.replace(trs[1],new); trs=tb._tbl.tr_lst
    while len(trs)-1<len(rows):
        tb._tbl.append(copy.deepcopy(trs[-1])); trs=tb._tbl.tr_lst
    for tr in trs[len(rows)+1:]: tb._tbl.remove(tr)
    for ri,row in enumerate(rows,1):
        for ci,v in enumerate(row):
            cell_set(tb.cell(ri,ci),v,size,False,False if ci else None)
            tb.cell(ri,ci).margin_top=tb.cell(ri,ci).margin_bottom=Emu(25000)
        if rowh: tb.rows[ri].height=rowh

# ---------------- Slide 1 ----------------
s=S[0]
setlines(shp(s,7),["PowerGrid: Smart Meter Electricity Consumption Analytics"],24)
setlines(shp(s,8),["Problem statement no. 15   ·   Domain: Energy"])
tb=table(s,2)
for ci,v in enumerate(["1",NAME,REG,"Full project"]): cell_set(tb.cell(1,ci),v,12)
for tr in tb._tbl.tr_lst[2:]: tb._tbl.remove(tr)            # delete the last 3 rows
shp(s,10)._element.getparent().remove(shp(s,10)._element)   # template hint about adding rows
setlines(shp(s,11),[("Database: ","MySQL 8 (relational)  +  MongoDB (hourly readings)")])
setlines(shp(s,12),[("Guide / Examiner: ","[Guide name]     "),("Date: ","19 Nov 2026")])
setlines(shp(s,13),[("GitHub: ","[repository link]")])

# ---------------- Slide 2 ----------------
s=S[1]
replace_pic(s,5,R+"docs/er_diagram.png")
fill_table(table(s,3),[("area","area_id","–"),("tariff","tariff_id","–"),("tariff_slab","slab_id","tariff_id"),
  ("consumer","consumer_id","area_id"),("service_connection","connection_id","consumer_id, tariff_id"),
  ("meter","meter_id","connection_id"),("monthly_usage","meter_id + usage_month","meter_id"),
  ("bill","bill_id","connection_id"),("payment","payment_id","bill_id")],8.5,rowh=Emu(228600))
setlines(shp(s,10),[("Key FDs: ","connection_id → consumer, tariff;  tariff_id → fixed_charge"),
  ("Highest normal form: ","3NF"),
  ("Redundancy removed: ","slab rates, areas and tariffs held once in lookup tables; bills reference a connection")],10)

# ---------------- Slide 3 ----------------
s=S[2]
ddl="""-- bill: amounts are filled by trigger
CREATE TABLE bill (
  bill_id INT PRIMARY KEY AUTO_INCREMENT,
  connection_id INT NOT NULL,
  bill_month DATE NOT NULL,
  units_consumed DECIMAL(10,2) NOT NULL
      CHECK (units_consumed >= 0),
  amount DECIMAL(12,2) NULL,
  status ENUM('PENDING','PAID','OVERDUE')
      NOT NULL DEFAULT 'PENDING',
  FOREIGN KEY (connection_id)
    REFERENCES service_connection(connection_id),
  UNIQUE (connection_id, bill_month)
);""".split("\n")
setlines(shp(s,6),ddl,8)
setlines(shp(s,7),[("Trigger: ","trg_bill_calc, BEFORE INSERT on bill. Slab-wise energy charge + fixed charge + 5% tax = amount; sets due date"),
 ("View: ","v_bill_detail joins bill, consumer, area and tariff and adds the season"),
 ("Rows loaded: ","6,856 across 9 tables (150 consumers, 2,100 bills, 1,957 payments)")],10)
fill_table(table(s,4),[
 ("Revenue by area and tariff","JOIN, SUM, GROUP BY, subquery","Industrial = 62.6% of billing (Rs 97.5 L of 155.9 L)"),
 ("Defaulters (2+ overdue bills)","HAVING, SUM, ORDER BY, LIMIT","Top 4, all in Peenya, owe Rs 11.5 L"),
 ("Consumption slabs","CTE, CASE, AVG","58 connections in 201-400 kWh; 26 above 1000"),
 ("Month-on-month change","CTE, LAG() window","Mar +16.1% (summer); Jul -10.8%")],9,rowh=Emu(401320))
replace_pic(s,10,R+"docs/sql_result_defaulters.png")

# ---------------- Slide 4 ----------------
s=S[3]
code="""import sqlite3            # DB-API; use
import pandas as pd      # mysql.connector for MySQL

conn = sqlite3.connect("powergrid.db")
cur = conn.cursor()
cur.execute(\"\"\"SELECT area_name, season,
   AVG(units_consumed) FROM v_bill_detail
   WHERE bill_year = 2025
   GROUP BY area_name, season\"\"\")
df = pd.DataFrame(cur.fetchall(),
     columns=[d[0] for d in cur.description])
df.pivot(index="area_name", columns="season").plot.bar()""".split("\n")
setlines(shp(s,6),code,8.5)
setlines(shp(s,7),["Used for:  loading data  ·  running queries  ·  pandas analysis  ·  matplotlib charts"],10)
replace_pic(s,8,R+"charts/chart_area_season.png"); replace_pic(s,9,R+"charts/chart_revenue_trend.png")
setlines(shp(s,12),[("Insight 1:  ","Domestic use is 51% higher in summer (282 kWh) than monsoon (187 kWh)."),
 ("Insight 2:  ","Billing peaks at Rs 14.4 L in Mar-Apr, then falls 10.8% in July."),
 ("Insight 3:  ","90.6% of billed revenue collected; only 78-84% for Oct-Dec bills.")],12)
for para in shp(s,12).text_frame.paragraphs:
    pass

# ---------------- Slide 5 ----------------
s=S[4]
doc="""{
 "_id": ObjectId("..."),
 "meter_id": 12,
 "serial_no": "PGM-000012",
 "consumer_id": 11,
 "area": "Indiranagar",
 "category": "Domestic",
 "ts": ISODate("2025-06-10T02:00Z"),
 "hour": 2,
 "kwh": 3.12,
 "voltage": 229.6,
 "power_factor": 0.93
}""".split("\n")
setlines(shp(s,6),doc,8.5)
setlines(shp(s,7),["Indexes: ts · (meter_id, ts) · (area, ts) · (hour, kwh)"],10)
setlines(shp(s,8),["CRUD shown: insert · find · update · delete"],11)
agg="""db.meter_readings.aggregate([
 { $group: {
     _id: "$hour",
     total_kwh: { $sum: "$kwh" },
     avg_kwh: { $avg: "$kwh" } } },
 { $sort: { total_kwh: -1 } },
 { $limit: 5 }
])
// + abnormal-usage: daily total
//   vs meter average ($unwind,$match)""".split("\n")
setlines(shp(s,11),agg,8.5)
replace_pic(s,12,R+"docs/mongo_output.png")
fill_table(table(s,6),[("Schema","Fixed","Flexible"),("Relations","FK + JOIN","meter_id reference"),
  ("Best for","Billing, payments","Hourly time series"),("Our choice","Bills, tariffs","21,600 readings")],9,reset=False)
setlines(shp(s,15),["Why a document model: each hourly reading is a self-contained event (24 per meter per day). New sensor fields need no ALTER TABLE, and time-based indexes keep range scans fast."],9.5)

# ---------------- Slide 6 ----------------
s=S[5]
setlines(shp(s,6),["Finding 1: Industrial tariff gives 62.6% of revenue, and four Peenya accounts owe Rs 11.5 L.",
 "Finding 2: Summer lifts domestic load 51%; plan capacity before March.",
 "Finding 3: Hourly data flags 3 abnormal meters: night surge (#12), 3.1x spike (#68), 3 dead days (#100)."],11)
setlines(shp(s,8),["Challenge: keeping SQL bills and MongoDB readings consistent.",
 "How we solved it: hourly kWh is rolled up into monthly_usage and the trigger prices each bill.",
 "Learning: SQL for billing integrity, MongoDB for high-volume time series."],10.5)
setlines(shp(s,11),["Show the schema in MySQL","Insert a bill row that fires the trigger","Run the defaulter and month-on-month queries",
 "Run analysis.py and show the charts","Run CRUD, peak-hour and abnormal-usage pipelines; MapReduce"],13)
setlines(shp(s,12),[("Files submitted: ","01_schema.sql · 02_trigger.sql · 03_dml.sql · 04_data.sql · 05_queries.sql · analysis.py / notebook · MongoDB scripts · MapReduce and Hive · README")],11)
p.save(OUT); print("saved")
