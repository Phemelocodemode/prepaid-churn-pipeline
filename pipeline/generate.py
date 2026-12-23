"""Make synthetic data for an invented South African prepaid mobile network.

Everything here is made up: customers, numbers (all start with 099, which is not a mobile prefix), recharges
and usage. The mess is on purpose, because the silver layer has to fix it:
  * the recharge system and the network write phone numbers differently (0991234567 / +27 99 123 4567 / 27991234567)
  * the network re-sends some usage a few days later with corrected figures
  * data volumes arrive in MB or GB
  * numbers of people who left are given to new customers, so a phone number is not a customer
Same seed -> same data.
"""
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2027
N_START, N_JOIN = 5000, 1100          # customers on day one, and customers who join later
START, END = "2026-03-01", "2026-11-30"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

PROVINCES = {"Gauteng": 0.30, "KwaZulu-Natal": 0.19, "Eastern Cape": 0.12, "Western Cape": 0.12, "Limpopo": 0.09,
             "Mpumalanga": 0.07, "North West": 0.05, "Free State": 0.04, "Northern Cape": 0.02}
# recharge habit: (share, usual days between recharges, how irregular, usual rand, MB a day)
HABITS = {
    "daily": (0.30, 2.5, 0.45, 10, 140),
    "weekly": (0.35, 7, 0.35, 32, 220),
    "payday": (0.20, 29, 0.10, 159, 420),
    "occasional": (0.15, 17, 0.45, 22, 45),
}
VOUCHERS = np.array([2, 5, 10, 12, 15, 20, 29, 30, 50, 55, 79, 99, 110, 149, 180, 199, 249, 299])
MONTHLY_CHURN = 0.05


def main():
    rng = np.random.default_rng(SEED)
    days = pd.date_range(START, END)
    n_days, n = len(days), N_START + N_JOIN
    prov = np.array(list(PROVINCES))
    province = rng.choice(prov, n, p=list(PROVINCES.values()))
    names = np.array(list(HABITS))
    habit = rng.choice(names, n, p=[v[0] for v in HABITS.values()])
    gap, irregular, rand_, mb = (np.array([HABITS[h][i] for h in habit], float) for i in (1, 2, 3, 4))
    gap, rand_, mb = gap * rng.lognormal(0, 0.18, n), rand_ * rng.lognormal(0, 0.35, n), mb * rng.lognormal(0, 0.6, n)
    handset = rng.choice(["Smartphone", "Feature phone"], n, p=[0.82, 0.18])
    mb = np.where(handset == "Feature phone", 0, mb)
    joined = np.where(np.arange(n) < N_START, -rng.integers(30, 2500, n), rng.integers(5, n_days - 20, n))
    joined[N_START:] = np.sort(joined[N_START:])

    # ---------- a long tower fault in the Eastern Cape: more dropped calls, more people leaving ----------
    fault = np.zeros((len(prov), n_days), bool)
    f0, f1 = (days.get_loc(d) for d in ("2026-07-10", "2026-08-25"))
    fault[list(prov).index("Eastern Cape"), f0:f1] = True
    p_ix = np.array([list(prov).index(p) for p in province])

    # ---------- who leaves, when, and how ----------
    leave = np.full(n, 10**6)
    base = MONTHLY_CHURN / 30 * np.select([habit == "occasional", habit == "payday"], [1.5, 0.6], 1.0) * rng.lognormal(0, 0.4, n)
    for i in range(n):
        hazard = base[i] * np.where(fault[p_ix[i]], 2.6, 1.0)
        hit = np.nonzero(rng.random(n_days) < hazard)[0]
        hit = hit[hit > max(joined[i], 0) + 10]
        if len(hit):
            leave[i] = hit[0]
    # fade: recharges and usage shrink first. sudden: no warning at all. angry: complaints, then gone.
    how = np.where(leave < n_days, rng.choice(["fade", "sudden", "angry"], n, p=[0.55, 0.30, 0.15]), "stayed")
    fade_len = rng.integers(18, 50, n)

    # ---------- phone numbers: some numbers of people who left go to new customers 60+ days later ----------
    number = np.array([990000000 + int(x) for x in rng.choice(9_999_999, n, replace=False)])
    free = sorted((int(leave[i]) + 60, i) for i in range(n) if leave[i] < n_days)
    recycled = 0
    for j in range(N_START, n):
        if free and free[0][0] <= joined[j] and rng.random() < 0.45:
            number[j] = number[free.pop(0)[1]]
            recycled += 1

    # ---------- everyday life, one customer at a time ----------
    dow = days.day_of_week.to_numpy()
    rech, use, comp = [], [], []
    for i in range(n):
        first, last = max(joined[i], 0), min(leave[i], n_days - 1)
        t = np.arange(n_days)
        strength = np.ones(n_days)   # 1 = normal behaviour, falls towards 0.25 while someone fades out
        if how[i] == "fade":
            strength = np.clip(1 - 0.75 * (t - (leave[i] - fade_len[i])) / fade_len[i], 0.25, 1)
        # innocent look-alikes: a quiet spell (trip, other SIM, broke month), then back to normal
        away = np.zeros(n_days, bool)
        for _ in range(rng.poisson(0.55)):
            s = int(rng.integers(0, n_days))
            if rng.random() < 0.45:
                away[s:s + int(rng.integers(5, 22))] = True
            else:
                strength[s:s + int(rng.integers(10, 35))] *= rng.uniform(0.35, 0.8)

        d = first if joined[i] >= 0 else first + rng.uniform(0, gap[i])
        since = np.full(n_days, 99.0)
        while d <= last:
            k = int(d)
            if away[k]:
                d += 1
                continue
            amt = VOUCHERS[np.abs(VOUCHERS - rand_[i] * strength[k] ** 0.7 * rng.lognormal(0, 0.3)).argmin()]
            rech.append((i, k, amt))
            step = max(gap[i] * rng.gamma(1 / irregular[i] ** 2, irregular[i] ** 2) / strength[k], 0.4)
            since[k:] = np.arange(n_days - k) / max(gap[i], 1)
            d += step
        on = (t >= first) & (t <= last) & ~away
        p_use = np.where(since <= 1, 0.88, np.where(since <= 2, 0.6, 0.35)) * strength ** 0.5
        k = np.nonzero(on & (rng.random(n_days) < p_use))[0]
        m = len(k)
        if m:
            wk = np.where(dow[k] >= 5, 1.2, 1.0) * strength[k]
            calls = rng.poisson(3.2 * wk)
            bad = np.where(fault[p_ix[i], k], 0.16, 0.025) * (3 if how[i] == "angry" else 1)
            drops = rng.binomial(calls, np.minimum(bad, 0.6))
            use.append(pd.DataFrame(dict(c=i, k=k, calls=calls, dropped=drops,
                                         minutes=np.round(calls * rng.gamma(2, 1.1, m), 1), sms=rng.poisson(0.5, m),
                                         mb=np.round(mb[i] * wk * rng.lognormal(0, 0.7, m), 1))))
        if how[i] == "angry":
            for _ in range(int(rng.integers(1, 4))):
                k0 = leave[i] - int(rng.integers(0, 25))
                if k0 >= first:
                    comp.append((i, k0, rng.choice(["Dropped calls", "Airtime disappeared", "Slow data"], p=[0.5, 0.35, 0.15])))
        for _ in range(rng.poisson(0.10 * max(last - first, 0) / n_days)):   # ordinary complaints
            comp.append((i, int(rng.integers(first, last + 1)), rng.choice(["Dropped calls", "Airtime disappeared", "Slow data", "Other"])))

    cust_id = np.array([f"K{i:05d}" for i in range(1, n + 1)])

    # ---------- recharges ----------
    r = pd.DataFrame(rech, columns=["c", "k", "amount"])
    hours = np.array([3, 1, 1, 1, 2, 8, 22, 34, 36, 34, 34, 38, 44, 42, 38, 40, 48, 60, 62, 54, 44, 32, 18, 8], float)
    r["ts"] = days.to_numpy()[r.k] + pd.to_timedelta(rng.choice(24, len(r), p=hours / hours.sum()) * 3600 + rng.integers(0, 3600, len(r)), unit="s")
    r = r.sort_values(["ts", "c"], kind="stable").reset_index(drop=True)
    k = len(r)
    r["recharge_id"] = [f"R{x:08d}" for x in range(1, k + 1)]
    r["channel"] = rng.choice(["Spaza voucher", "Bank app", "USSD", "Supermarket"], k, p=[0.41, 0.27, 0.20, 0.12])
    r["product"] = np.where(handset[r.c] == "Feature phone", "Airtime", rng.choice(["Airtime", "Data bundle", "Voice bundle"], k, p=[0.45, 0.42, 0.13]))
    r["status"] = np.where(rng.random(k) < 0.015, "FAILED", "SUCCESS")
    num = number[r.c]
    style = rng.random(k)
    r["msisdn"] = np.where(style < 0.75, [f"0{x}" for x in num],
                           np.where(style < 0.92, [f"+27 {str(x)[:2]} {str(x)[2:5]} {str(x)[5:]}" for x in num], [f"27{x}" for x in num]))
    r["amount"] = np.where(rng.random(k) < 0.05, "R" + r.amount.astype(str), r.amount.map("{:.2f}".format))
    broken = rng.random(k) < 0.0008
    half = rng.random(k) < 0.5
    r.loc[broken & half, "amount"] = "N/A"
    r.loc[broken & ~half, "msisdn"] = "UNKNOWN"
    r["recharge_ts"] = r.ts.dt.strftime("%Y-%m-%d %H:%M:%S")
    dup = r[rng.random(k) < 0.006].copy()   # sent twice: again in the next day's file
    dup["k"] = np.minimum(dup.k + 1, n_days - 1)
    r_out = pd.concat([r, dup], ignore_index=True)

    # ---------- usage ----------
    u = pd.concat(use, ignore_index=True).sort_values(["k", "c"], kind="stable").reset_index(drop=True)
    m = len(u)
    u["version"], u["file_k"] = 1, u.k
    fix = u[(rng.random(m) < 0.02) & (u.k < n_days - 4)].copy()   # corrected figures, 1 to 3 days later
    first_sent = fix.index
    fix["version"], fix["file_k"] = 2, fix.k + rng.integers(1, 4, len(fix))
    u.loc[first_sent, "minutes"] = (u.minutes[first_sent] * 0.5).round(1)   # the first version was incomplete
    u.loc[first_sent, "mb"] = (u.mb[first_sent] * 0.5).round(1)
    u_out = pd.concat([u, fix], ignore_index=True)
    in_gb = (u_out.mb >= 100) & (rng.random(len(u_out)) < 0.25)
    u_out["data_volume"] = np.where(in_gb, (u_out.mb / 1000).map("{:.4f}".format) + " GB", u_out.mb.map("{:.1f}".format) + " MB")
    u_out["msisdn"] = [f"27{x}" for x in number[u_out.c]]
    u_out["usage_date"] = days.strftime("%Y-%m-%d").to_numpy()[u_out.k]

    # ---------- write ----------
    if RAW.exists():
        shutil.rmtree(RAW)
    for d in ("recharges", "usage"):
        (RAW / d).mkdir(parents=True)
    label = days.strftime("%Y-%m-%d")
    for day, g in r_out.groupby("k"):
        g[["recharge_id", "msisdn", "recharge_ts", "amount", "product", "channel", "status"]].to_csv(
            RAW / "recharges" / f"recharges_{label[day]}.csv", index=False)
    for day, g in u_out.groupby("file_k"):
        g[["msisdn", "usage_date", "version", "calls", "dropped", "minutes", "sms", "data_volume"]].rename(
            columns={"dropped": "dropped_calls"}).to_csv(RAW / "usage" / f"usage_{label[day]}.csv", index=False)
    joined_date = (days[0] + pd.to_timedelta(joined, unit="D")).strftime("%Y-%m-%d")
    pd.DataFrame(dict(customer_id=cust_id, province=province, handset=handset, joined_date=joined_date)).to_csv(RAW / "customers.csv", index=False)
    pd.DataFrame(dict(msisdn=[f"0{x}" for x in number], customer_id=cust_id, assigned_from=joined_date)).to_csv(RAW / "number_assignments.csv", index=False)
    c = pd.DataFrame(comp, columns=["c", "k", "reason"]).sort_values(["k", "c"], kind="stable")
    pd.DataFrame(dict(complaint_id=[f"Q{x:05d}" for x in range(1, len(c) + 1)], customer_id=cust_id[c.c], complaint_date=label.to_numpy()[c.k],
                      reason=c.reason.to_numpy())).to_csv(RAW / "complaints.csv", index=False)
    # The answer key. The pipeline only uses it in tests, never to score customers.
    ok = ~broken
    manifest = dict(recharge_rows=len(r_out), recharges=k, recharge_duplicates=len(dup), recharge_broken=int(broken.sum()),
                    usage_rows=len(u_out), usage_days=m, usage_corrections=len(fix), total_mb=round(float(u.mb.sum() - u.mb[first_sent].sum() + fix.mb.sum()), 1),
                    recycled_numbers=recycled, customers=n, really_left=int((leave < n_days).sum()),
                    success_rand=int(pd.to_numeric(r.amount[ok & (r.status == "SUCCESS")].str.replace("R", "")).sum()))
    (RAW / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(manifest)


if __name__ == "__main__":
    main()
