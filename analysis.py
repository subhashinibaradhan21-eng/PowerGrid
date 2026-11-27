"""
analysis.py - Python DB-API analysis of PowerGrid billing data.
Uses sqlite3 (DB-API 2.0) so it runs anywhere; to run on MySQL replace the two
connect lines with:   import mysql.connector
                      conn = mysql.connector.connect(host="localhost", user="root", password="...", database="powergrid")
Everything else (cursor, execute, fetchall) is identical because both follow DB-API.
"""
import sqlite3, os, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
conn = sqlite3.connect(f"{ROOT}/data/powergrid.db")
cur = conn.cursor()

def run(sql):
    cur.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])

BLUE, GREEN, AMBER, GREY = "#0063AF", "#1DB954", "#F2A33A", "#5B6770"
plt.rcParams.update({"font.family": "Carlito", "font.size": 12, "axes.spines.top": False, "axes.spines.right": False})

# ---- Chart 1: consumption by area and season -------------------------------------------------
df = run("""SELECT area_name, season, ROUND(AVG(units_consumed),1) AS avg_units
            FROM v_bill_detail WHERE bill_year=2025 GROUP BY area_name, season""")
# Peenya (industrial) would swamp the scale, so show household+shop areas and note it
dom = run("""SELECT area_name, season, ROUND(AVG(units_consumed),1) AS avg_units
             FROM v_bill_detail WHERE bill_year=2025 AND category IN ('Domestic','Commercial')
             GROUP BY area_name, season""")
piv = dom.pivot(index="area_name", columns="season", values="avg_units")[["Winter", "Summer", "Monsoon"]]
piv = piv.loc[piv.mean(axis=1).sort_values(ascending=False).index]
fig, ax = plt.subplots(figsize=(6.2, 4.4), dpi=200)
piv.plot.bar(ax=ax, color=[BLUE, AMBER, GREEN], width=.78)
ax.set_xlabel(""); ax.set_ylabel("Avg units (kWh) per connection per month")
ax.set_title("Consumption by area and season (domestic + commercial)", fontsize=13, color=BLUE, loc="left", fontweight="bold")
plt.setp(ax.get_xticklabels(), rotation=30, ha="right"); ax.legend(frameon=False, ncol=3, loc="upper right", fontsize=10)
ax.grid(axis="y", alpha=.25); fig.tight_layout(); fig.savefig(f"{ROOT}/charts/chart_area_season.png"); plt.close(fig)
piv.to_csv(f"{ROOT}/charts/area_season.csv")

# ---- Chart 2: monthly revenue billed vs collected, with units -------------------------------
mon = run("""SELECT v.bill_mon AS m, SUM(v.units_consumed) AS units, SUM(v.amount) AS billed,
                    COALESCE(SUM(p.paid),0) AS collected
             FROM v_bill_detail v
             LEFT JOIN (SELECT bill_id, SUM(amount_paid) AS paid FROM payment GROUP BY bill_id) p ON p.bill_id=v.bill_id
             WHERE v.bill_year=2025 GROUP BY v.bill_mon ORDER BY v.bill_mon""")
fig, ax = plt.subplots(figsize=(6.2, 4.4), dpi=200)
x = mon["m"]; lab = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
ax.bar(x, mon["billed"]/1e5, color="#BBD7EE", label="Billed", width=.7)
ax.plot(x, mon["collected"]/1e5, color=BLUE, marker="o", lw=2.4, label="Collected")
ax.set_xticks(x); ax.set_xticklabels(lab); ax.set_ylabel("Revenue (Rs. lakh)")
ax.set_title("Monthly revenue: billed vs collected (2025)", fontsize=13, color=BLUE, loc="left", fontweight="bold")
pk = mon.loc[mon["billed"].idxmax()]
ax.annotate(f"Peak: {lab[int(pk['m'])-1]}", (pk["m"], pk["billed"]/1e5), xytext=(0, 8), textcoords="offset points", ha="center", color=GREY, fontsize=10)
ax.legend(frameon=False, loc="lower right"); ax.grid(axis="y", alpha=.25); fig.tight_layout()
fig.savefig(f"{ROOT}/charts/chart_revenue_trend.png"); plt.close(fig)
mon.to_csv(f"{ROOT}/charts/monthly_revenue.csv", index=False)

# ---- Numbers quoted in the presentation ------------------------------------------------------
s = run("""SELECT season, ROUND(AVG(units_consumed),1) AS avg_units FROM v_bill_detail
           WHERE bill_year=2025 AND category='Domestic' GROUP BY season""")
print("Domestic avg units by season:\n", s.to_string(index=False))
tot = run("SELECT ROUND(SUM(amount),0) AS billed FROM v_bill_detail WHERE bill_year=2025")
col = run("SELECT ROUND(SUM(amount_paid),0) AS collected FROM payment WHERE paid_on<='2026-01-31'")
print("Billed", tot.iloc[0,0], "Collected", col.iloc[0,0], "pct", round(100*col.iloc[0,0]/tot.iloc[0,0],1))
rev = run("""SELECT category, ROUND(SUM(amount),0) AS billed FROM v_bill_detail WHERE bill_year=2025 GROUP BY category ORDER BY billed DESC""")
print(rev.to_string(index=False))
print(mon.round(0).to_string(index=False))
conn.close()
