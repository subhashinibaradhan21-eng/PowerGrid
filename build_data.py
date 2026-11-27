"""
build_data.py - generates all PowerGrid data deterministically (seed 15).
Writes:
  sql/04_data.sql        MySQL INSERT script (area, tariff, slabs, consumers, connections,
                         meters, monthly_usage, bills, payments)
  data/powergrid.db      SQLite copy of the same data (used by analysis.py / verification)
  data/readings.ndjson   hourly smart-meter readings for MongoDB (mongoimport)
  data/readings.csv      same readings as CSV for the MapReduce / Hive example
"""
import random, math, json, csv, sqlite3, os, datetime as dt
from calendar import monthrange

random.seed(15)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASOF = dt.date(2026, 1, 31)

AREAS = [("Indiranagar","Urban"),("Koramangala","Urban"),("Whitefield","Urban"),
         ("Yelahanka","Semi-urban"),("Peenya Industrial","Industrial"),
         ("Electronic City","Urban"),("Devanahalli","Rural"),("Hoskote","Rural")]
N_CONSUMERS = [20,22,22,18,16,18,16,18]
MIX = {  # tariff mix per area
 "Indiranagar":{"Domestic":.8,"Commercial":.2}, "Koramangala":{"Domestic":.78,"Commercial":.22},
 "Whitefield":{"Domestic":.8,"Commercial":.2}, "Yelahanka":{"Domestic":.85,"Commercial":.15},
 "Peenya Industrial":{"Industrial":.5,"Commercial":.4,"Domestic":.1},
 "Electronic City":{"Commercial":.5,"Domestic":.5},
 "Devanahalli":{"Domestic":.6,"Agricultural":.4}, "Hoskote":{"Domestic":.55,"Agricultural":.45}}
TARIFFS = {"Domestic":(50,[(0,100,3.0),(100,200,4.5),(200,400,6.5),(400,None,8.0)]),
           "Commercial":(150,[(0,200,7.0),(200,500,8.5),(500,None,10.0)]),
           "Industrial":(500,[(0,1000,6.5),(1000,5000,7.5),(5000,None,8.5)]),
           "Agricultural":(25,[(0,500,1.5),(500,None,2.5)])}
TARIFF_ID = {c:i+1 for i,c in enumerate(TARIFFS)}
FIRST = "Aarav Vivaan Aditya Arjun Rohan Karthik Suresh Ramesh Manoj Naveen Praveen Harish Kiran Vikram Anil Sanjay Deepak Mahesh Rajesh Venkat Ananya Diya Meera Priya Kavya Lakshmi Divya Sneha Pooja Nisha Revathi Shruti Anjali Swathi Latha Geetha Sowmya Bhavana".split()
LAST = "Reddy Sharma Nair Iyer Gowda Rao Patel Kumar Singh Menon Shetty Hegde Naidu Pillai Joshi Kulkarni Bhat Murthy Prasad Acharya".split()
SEASON_F = {"Domestic":{"Summer":1.35,"Monsoon":.90,"Winter":1.0},
            "Commercial":{"Summer":1.20,"Monsoon":1.0,"Winter":.95},
            "Industrial":{"Summer":1.03,"Monsoon":.98,"Winter":1.0},
            "Agricultural":{"Summer":1.30,"Monsoon":.60,"Winter":1.10}}
def season(m): return "Summer" if m in (3,4,5,6) else "Monsoon" if m in (7,8,9) else "Winter"
def base_units(cat, zone):
    if cat=="Domestic": return random.uniform(75,190) if zone=="Rural" else random.uniform(140,330)
    if cat=="Commercial": return random.uniform(350,1400)
    if cat=="Industrial": return random.uniform(3500,11000)
    return random.uniform(300,850)

def bill_amount(cat, units):
    fixed, slabs = TARIFFS[cat]
    e = sum(max(0, min(units, hi if hi is not None else 1e9) - lo) * r for lo,hi,r in slabs)
    return round(e,2), fixed, round((e+fixed)*0.05,2), round((e+fixed)*1.05,2)

# ---------------- consumers / connections / meters ----------------
consumers, conns, meters = [], [], []
used_phone=set(); cid=0
for (aname,zone),n in zip(AREAS,N_CONSUMERS):
    aid = AREAS.index((aname,zone))+1
    for _ in range(n):
        cid+=1
        name=f"{random.choice(FIRST)} {random.choice(LAST)}"
        while True:
            ph=str(random.choice([9,8,7,6]))+"".join(random.choice("0123456789") for _ in range(9))
            if ph not in used_phone: used_phone.add(ph); break
        consumers.append(dict(id=cid,name=name,phone=ph,email=f"{name.lower().replace(' ','.')}{cid}@mail.in",
                              addr=f"{random.randint(1,240)}, {random.choice(['1st','2nd','3rd','4th','5th'])} Cross, {aname}",area=aid,zone=zone,aname=aname))
for c in consumers:
    mix=MIX[c["aname"]]
    cat=random.choices(list(mix),list(mix.values()))[0]
    conns.append(dict(consumer=c["id"],cat=cat,zone=c["zone"],aname=c["aname"],area=c["area"]))
# ~25 consumers hold a second connection of a different tariff
for c in random.sample(consumers,25):
    alt=[t for t in MIX[c["aname"]] if t!=[x for x in conns if x["consumer"]==c["id"]][0]["cat"]]
    if not alt:
        alt=["Commercial"] if c["zone"]!="Rural" else ["Agricultural"]
    conns.append(dict(consumer=c["id"],cat=random.choice(alt),zone=c["zone"],aname=c["aname"],area=c["area"]))
conns.sort(key=lambda x:x["consumer"])
for i,x in enumerate(conns,1):
    x["id"]=i; x["connected_on"]=dt.date(random.randint(2016,2024),random.randint(1,12),random.randint(1,28))
    x["base"]=base_units(x["cat"],x["zone"])
    x["meter_id"]=i
    x["serial"]=f"PGM-{i:06d}"
    x["mtype"]="3-phase" if x["cat"] in("Industrial","Commercial") and x["base"]>600 or x["cat"]=="Industrial" else "1-phase"
    x["installed"]=x["connected_on"]+dt.timedelta(days=random.randint(1,30))

# ---------------- monthly usage (Jan 2025 .. Jan 2026) ----------------
months=[dt.date(2025,m,1) for m in range(1,13)]+[dt.date(2026,1,1)]
usage={}
for x in conns:
    for mo in months:
        f=SEASON_F[x["cat"]][season(mo.month)]
        usage[(x["id"],mo)]=round(x["base"]*f*random.uniform(.9,1.1),2)

# ---------------- hourly readings for 30 sample meters, June 2025 ----------------
SHAPE={"Domestic":[.35,.3,.28,.28,.3,.45,.8,1.0,.8,.55,.5,.5,.55,.5,.5,.55,.7,1.0,1.4,1.9,2.0,1.8,1.1,.6],
       "Commercial":[.15,.15,.15,.15,.15,.2,.4,.8,1.3,1.6,1.7,1.7,1.5,1.6,1.7,1.7,1.6,1.4,1.0,.7,.4,.25,.2,.15],
       "Industrial":[.95,.95,.95,.95,.95,1.0,1.05,1.1,1.1,1.1,1.1,1.1,1.0,1.05,1.1,1.1,1.1,1.05,1.0,.95,.95,.95,.95,.95],
       "Agricultural":[.15,.15,.15,.15,.3,1.8,2.2,2.0,1.0,.2,.15,.15,.15,.15,.15,.3,1.2,2.0,2.0,.8,.2,.15,.15,.15]}
by_cat={}
for x in conns: by_cat.setdefault(x["cat"],[]).append(x)
sample=(random.sample(by_cat["Domestic"],14)+random.sample(by_cat["Commercial"],8)+
        random.sample(by_cat["Industrial"],4)+random.sample(by_cat["Agricultural"],4))
sample.sort(key=lambda x:x["id"])
JUNE=dt.date(2025,6,1)
ANOM={sample[2]["id"]:"night_surge", sample[11]["id"]:"spike_day", sample[17]["id"]:"dead_meter"}
readings=[]
for x in sample:
    target=usage[(x["id"],JUNE)]
    raw=[]
    for d in range(1,31):
        wd=dt.date(2025,6,d).weekday()
        dayf=random.uniform(.85,1.15)*(1.1 if x["cat"]=="Domestic" and wd>=5 else .6 if x["cat"]=="Commercial" and wd>=5 else 1)
        for h in range(24):
            raw.append([d,h,SHAPE[x["cat"]][h]*dayf*random.uniform(.8,1.2)])
    k=target/sum(r[2] for r in raw)
    for r in raw: r[2]*=k
    a=ANOM.get(x["id"])
    for r in raw:
        d,h,v=r
        if a=="night_surge" and d in (9,10,11,12,13,14) and 0<=h<=4: r[2]=random.uniform(2.6,3.4)   # AC / bypass running all night
        if a=="spike_day" and d==18: r[2]=v*3.2                                                       # single-day spike
        if a=="dead_meter" and d in (21,22,23): r[2]=0.0                                              # meter / comms fault
    tot=0
    for d,h,v in raw:
        v=round(v,3); tot+=v
        readings.append(dict(meter_id=x["id"],serial_no=x["serial"],consumer_id=x["consumer"],area=x["aname"],
            category=x["cat"],ts=dt.datetime(2025,6,d,h),hour=h,kwh=v,
            voltage=round(random.gauss(230,3.5),1),power_factor=round(min(.99,max(.75,random.gauss(.93,.04))),2)))
    usage[(x["id"],JUNE)]=round(tot,2)   # SQL June units == sum of Mongo hourly readings

# ---------------- bills & payments ----------------
bills=[]; pays=[]
profile={}
ids=[x["id"] for x in conns]; random.shuffle(ids)
nd=14
for i in ids[:nd]: profile[i]=("defaulter",random.randint(4,10))
for i in ids[nd:nd+22]: profile[i]=("late",0)
for i in ids[nd+22:]: profile[i]=("good",0)
bid=0; pid=0
cat_of={x["id"]:x["cat"] for x in conns}
for x in conns:
    kind,stop=profile[x["id"]]
    for mo in months[:12]:
        bid+=1
        units=usage[(x["id"],mo)]
        e,f,t,amt=bill_amount(x["cat"],units)
        bdate=(mo.replace(day=28)+dt.timedelta(days=4)).replace(day=1)   # 1st of next month
        due=bdate+dt.timedelta(days=15)
        paid_on=None
        if kind=="defaulter" and mo.month>=stop: paid_on=None
        elif kind=="late": paid_on=bdate+dt.timedelta(days=random.randint(16,40))
        else:
            paid_on=bdate+dt.timedelta(days=random.randint(2,14))
            if random.random()<.03: paid_on=None            # one-off missed payment
        if paid_on and paid_on>ASOF: paid_on=None
        status="PAID" if paid_on else "OVERDUE"
        bills.append(dict(id=bid,conn=x["id"],month=mo,bdate=bdate,units=units,status=status,e=e,f=f,t=t,amt=amt,due=due))
        if paid_on:
            pid+=1
            pays.append(dict(id=pid,bill=bid,on=paid_on,amt=amt,mode=random.choices(["UPI","CARD","NETBANKING","CASH","CHEQUE"],[45,20,20,10,5])[0]))

# ---------------- MySQL data script ----------------
def q(v): return "NULL" if v is None else ("'"+str(v).replace("'","''")+"'" if isinstance(v,(str,dt.date)) else str(v))
def ins(table,cols,rows):
    out=[]
    for i in range(0,len(rows),200):
        chunk=",\n  ".join("("+", ".join(q(v) for v in r)+")" for r in rows[i:i+200])
        out.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n  {chunk};")
    return "\n".join(out)+"\n"
S=["-- 04_data.sql (MySQL) : generated by python/build_data.py, seed 15\nUSE powergrid;\n"]
S.append(ins("area",["area_id","area_name","zone_type"],[(i+1,a,z) for i,(a,z) in enumerate(AREAS)]))
S.append(ins("tariff",["tariff_id","category","fixed_charge"],[(TARIFF_ID[c],c,TARIFFS[c][0]) for c in TARIFFS]))
slab_rows=[];sid=0
for c,(fx,sl) in TARIFFS.items():
    for lo,hi,r in sl: sid+=1; slab_rows.append((sid,TARIFF_ID[c],lo,hi,r))
S.append(ins("tariff_slab",["slab_id","tariff_id","from_units","to_units","rate_per_unit"],slab_rows))
S.append(ins("consumer",["consumer_id","full_name","phone","email","address","area_id"],[(c["id"],c["name"],c["phone"],c["email"],c["addr"],c["area"]) for c in consumers]))
S.append(ins("service_connection",["connection_id","consumer_id","tariff_id","connected_on","status"],[(x["id"],x["consumer"],TARIFF_ID[x["cat"]],x["connected_on"],"ACTIVE") for x in conns]))
S.append(ins("meter",["meter_id","connection_id","serial_no","meter_type","installed_on"],[(x["meter_id"],x["id"],x["serial"],x["mtype"],x["installed"]) for x in conns]))
S.append(ins("monthly_usage",["meter_id","usage_month","units_kwh"],[(k[0],k[1],v) for k,v in sorted(usage.items())]))
S.append("-- bills: the trigger trg_bill_calc fills energy_charge, fixed_charge, tax_amount, amount, due_date\n")
S.append(ins("bill",["bill_id","connection_id","bill_month","bill_date","units_consumed","status"],[(b["id"],b["conn"],b["month"],b["bdate"],b["units"],b["status"]) for b in bills]))
S.append(ins("payment",["payment_id","bill_id","paid_on","amount_paid","mode"],[(p["id"],p["bill"],p["on"],p["amt"],p["mode"]) for p in pays]))
open(f"{ROOT}/sql/04_data.sql","w").write("\n".join(S))

# ---------------- SQLite copy (same data, dialect-adapted schema + trigger) ----------------
SQLITE_SCHEMA="""
CREATE TABLE area(area_id INTEGER PRIMARY KEY, area_name TEXT NOT NULL UNIQUE, zone_type TEXT NOT NULL);
CREATE TABLE tariff(tariff_id INTEGER PRIMARY KEY, category TEXT NOT NULL UNIQUE, fixed_charge REAL NOT NULL CHECK(fixed_charge>=0));
CREATE TABLE tariff_slab(slab_id INTEGER PRIMARY KEY, tariff_id INT NOT NULL REFERENCES tariff, from_units INT NOT NULL CHECK(from_units>=0),
  to_units INT, rate_per_unit REAL NOT NULL CHECK(rate_per_unit>0), UNIQUE(tariff_id,from_units), CHECK(to_units IS NULL OR to_units>from_units));
CREATE TABLE consumer(consumer_id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE, email TEXT UNIQUE, address TEXT NOT NULL, area_id INT NOT NULL REFERENCES area);
CREATE TABLE service_connection(connection_id INTEGER PRIMARY KEY, consumer_id INT NOT NULL REFERENCES consumer, tariff_id INT NOT NULL REFERENCES tariff, connected_on DATE NOT NULL, status TEXT NOT NULL DEFAULT 'ACTIVE');
CREATE TABLE meter(meter_id INTEGER PRIMARY KEY, connection_id INT NOT NULL UNIQUE REFERENCES service_connection, serial_no TEXT NOT NULL UNIQUE, meter_type TEXT NOT NULL, installed_on DATE NOT NULL);
CREATE TABLE monthly_usage(meter_id INT NOT NULL REFERENCES meter, usage_month DATE NOT NULL, units_kwh REAL NOT NULL CHECK(units_kwh>=0), PRIMARY KEY(meter_id,usage_month));
CREATE TABLE bill(bill_id INTEGER PRIMARY KEY, connection_id INT NOT NULL REFERENCES service_connection, bill_month DATE NOT NULL, bill_date DATE NOT NULL, due_date DATE,
  units_consumed REAL NOT NULL CHECK(units_consumed>=0), energy_charge REAL, fixed_charge REAL, tax_amount REAL, amount REAL, status TEXT NOT NULL DEFAULT 'PENDING', UNIQUE(connection_id,bill_month));
CREATE TABLE payment(payment_id INTEGER PRIMARY KEY, bill_id INT NOT NULL REFERENCES bill, paid_on DATE NOT NULL, amount_paid REAL NOT NULL CHECK(amount_paid>0), mode TEXT NOT NULL);
CREATE VIEW v_bill_detail AS
SELECT b.bill_id,b.connection_id,c.consumer_id,c.full_name,a.area_id,a.area_name,t.category,b.bill_month,
  CAST(strftime('%Y',b.bill_month) AS INTEGER) AS bill_year, CAST(strftime('%m',b.bill_month) AS INTEGER) AS bill_mon,
  CASE WHEN CAST(strftime('%m',b.bill_month) AS INTEGER) IN (3,4,5,6) THEN 'Summer'
       WHEN CAST(strftime('%m',b.bill_month) AS INTEGER) IN (7,8,9) THEN 'Monsoon' ELSE 'Winter' END AS season,
  b.units_consumed,b.amount,b.status,b.due_date
FROM bill b JOIN service_connection sc ON sc.connection_id=b.connection_id JOIN consumer c ON c.consumer_id=sc.consumer_id
JOIN area a ON a.area_id=c.area_id JOIN tariff t ON t.tariff_id=sc.tariff_id;
CREATE TRIGGER trg_bill_calc AFTER INSERT ON bill
BEGIN
  UPDATE bill SET
    energy_charge=ROUND((SELECT COALESCE(SUM(MAX(0,MIN(NEW.units_consumed,COALESCE(s.to_units,1000000000))-s.from_units)*s.rate_per_unit),0)
       FROM tariff_slab s WHERE s.tariff_id=(SELECT tariff_id FROM service_connection WHERE connection_id=NEW.connection_id)),2),
    fixed_charge=(SELECT fixed_charge FROM tariff WHERE tariff_id=(SELECT tariff_id FROM service_connection WHERE connection_id=NEW.connection_id)),
    due_date=date(NEW.bill_date,'+15 day')
  WHERE bill_id=NEW.bill_id;
  UPDATE bill SET tax_amount=ROUND((energy_charge+fixed_charge)*0.05,2), amount=ROUND((energy_charge+fixed_charge)*1.05,2) WHERE bill_id=NEW.bill_id;
END;
"""
os.makedirs(f"{ROOT}/data",exist_ok=True)
dbp=f"{ROOT}/data/powergrid.db"
if os.path.exists(dbp): os.remove(dbp)
con=sqlite3.connect(dbp); con.executescript(SQLITE_SCHEMA)
def many(t,cols,rows): con.executemany(f"INSERT INTO {t}({','.join(cols)}) VALUES({','.join('?'*len(cols))})",[tuple(str(v) if isinstance(v,dt.date) else v for v in r) for r in rows])
many("area",["area_id","area_name","zone_type"],[(i+1,a,z) for i,(a,z) in enumerate(AREAS)])
many("tariff",["tariff_id","category","fixed_charge"],[(TARIFF_ID[c],c,TARIFFS[c][0]) for c in TARIFFS])
many("tariff_slab",["slab_id","tariff_id","from_units","to_units","rate_per_unit"],slab_rows)
many("consumer",["consumer_id","full_name","phone","email","address","area_id"],[(c["id"],c["name"],c["phone"],c["email"],c["addr"],c["area"]) for c in consumers])
many("service_connection",["connection_id","consumer_id","tariff_id","connected_on","status"],[(x["id"],x["consumer"],TARIFF_ID[x["cat"]],x["connected_on"],"ACTIVE") for x in conns])
many("meter",["meter_id","connection_id","serial_no","meter_type","installed_on"],[(x["meter_id"],x["id"],x["serial"],x["mtype"],x["installed"]) for x in conns])
many("monthly_usage",["meter_id","usage_month","units_kwh"],[(k[0],k[1],v) for k,v in sorted(usage.items())])
many("bill",["bill_id","connection_id","bill_month","bill_date","units_consumed","status"],[(b["id"],b["conn"],b["month"],b["bdate"],b["units"],b["status"]) for b in bills])
many("payment",["payment_id","bill_id","paid_on","amount_paid","mode"],[(p["id"],p["bill"],p["on"],p["amt"],p["mode"]) for p in pays])
con.commit()
# verify: trigger amounts == python formula == amounts used in payment rows
bad=0
for b in bills:
    row=con.execute("SELECT energy_charge,fixed_charge,tax_amount,amount FROM bill WHERE bill_id=?",(b["id"],)).fetchone()
    if any(abs(a-c)>0.011 for a,c in zip(row,(b["e"],b["f"],b["t"],b["amt"]))): bad+=1
print("bills",len(bills),"payments",len(pays),"trigger mismatches vs python formula:",bad)
con.close()

# ---------------- MongoDB / MapReduce files ----------------
with open(f"{ROOT}/data/readings.ndjson","w") as f:
    for r in readings:
        f.write(json.dumps(dict(meter_id=r["meter_id"],serial_no=r["serial_no"],consumer_id=r["consumer_id"],area=r["area"],
            category=r["category"],ts={"$date":r["ts"].strftime("%Y-%m-%dT%H:%M:%SZ")},hour=r["hour"],kwh=r["kwh"],
            voltage=r["voltage"],power_factor=r["power_factor"]))+"\n")
with open(f"{ROOT}/data/readings.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["meter_id","area","category","ts","hour","kwh","voltage","power_factor"])
    for r in readings: w.writerow([r["meter_id"],r["area"],r["category"],r["ts"].strftime("%Y-%m-%d %H:%M:%S"),r["hour"],r["kwh"],r["voltage"],r["power_factor"]])
print("consumers",len(consumers),"connections",len(conns),"readings",len(readings),"anomaly meters",ANOM)
