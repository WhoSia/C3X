"""Conservative comparable MultiPV report: no mixed-depth CP gaps."""
def gap(report,pair):
    rows=report["rows"]
    if len(rows)!=2 or len(pair)!=2 or len(set(pair))!=2:return None
    by={r["pv"][0]:r for r in rows if r.get("pv")}
    if set(by)!=set(pair):return None
    if any(r["kind"]!="cp" or r["bound"]!="none" or type(r.get("depth")) is not int or r["depth"]<1 for r in rows):return None
    if rows[0]["depth"]!=rows[1]["depth"]:return None
    return by[pair[0]]["score"]-by[pair[1]]["score"]

def status(report,pair):
    g=gap(report,pair)
    if g is None:return "CENSORED"
    if g==0:return "TIE"
    return "ORDER_CONSISTENT" if report["best"]==pair[int(g<0)] else "ORDER_INCONSISTENT"
