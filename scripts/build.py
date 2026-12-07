#!/usr/bin/env python3
"""Build/check self-contained Surge modules and their release package. Standard library only."""
import argparse,csv,datetime,hashlib,io,json,pathlib,re,sys,zipfile
from urllib.parse import urlsplit
ROOT=pathlib.Path(__file__).resolve().parents[1]
KINDS=("bank","payment")
DOMAIN=re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
PUBLIC_SUFFIXES={"com.cn","net.cn","org.cn","gov.cn","edu.cn","ac.cn","co.uk","com.hk","com.tw"}
FORBIDDEN_TREES={"icbc.com","hxb.com","cmbc.com","cib.com","eg-bank.com","xccbank.com","qq.com","tencent.com","jd.com","alicdn.com"}
FORBIDDEN_ROOTS={"pingan.com","pingan.com.cn","ecitic.com"}
PACK_FILES=(
"bank.sgmodule","payment.sgmodule","bank.list","payment.list","domains.json","README.md","CHANGELOG.md",
"scripts/build.py","tests/test_build.py",".github/workflows/check.yml",
"audit/exclusions.csv","audit/change-summary.json","audit/upstream-domains.json",
"audit/endpoint-check.json","audit/additional-check.json","audit/search-evidence.json",
"audit/native-baseline-v1.0.0.json","audit/self-review-pages.json","audit/self-review-search.json",
"audit/self-review-results.json")
def need(ok,message):
    if not ok:raise ValueError(message)
def single_line(value,label):
    need(isinstance(value,str) and bool(value.strip()),"Empty or non-text "+label)
    need(not any(ord(c)<32 or ord(c)==127 or c in "\u0085\u2028\u2029" for c in value),"Control character in "+label)
def covers(rule,host):
    h=host.lower()
    if h.endswith("."):h=h[:-1]
    d=rule["domain"]
    return h==d or (rule["rule_type"]=="DOMAIN-SUFFIX" and h.endswith("."+d))
def detection_entries(rows):
    """Host List entries for a set of DIRECT domains: the bare host plus a wildcard for suffix rules."""
    entries=[]
    for row in rows:
        d=row["domain"];entries.append(d)
        if row["rule_type"]=="DOMAIN-SUFFIX":entries.append("*."+d)
    return entries
def match(host,rows):return any(covers(row,host) for row in rows)
def validate(data):
    need(isinstance(data,dict),"Data must be an object")
    need(isinstance(data.get("version"),str) and re.fullmatch(r"\d+\.\d+\.\d+",data["version"]),"Invalid version")
    date=data.get("review_date");single_line(date,"review_date")
    need(datetime.date.fromisoformat(date).isoformat()==date,"Invalid review date")
    seen=set()
    for kind in KINDS:
        rows=data.get(kind);need(isinstance(rows,list) and bool(rows),"Empty or missing "+kind)
        for row in rows:
            need(isinstance(row,dict),"Rule must be an object")
            for field in ("domain","rule_type","group","institution","review_date","source_url","evidence_type","evidence_note"):
                single_line(row.get(field),field)
            d=row["domain"];t=row["rule_type"]
            need(DOMAIN.fullmatch(d) and d not in PUBLIC_SUFFIXES,"Invalid or overly broad domain: "+d)
            need(t in ("DOMAIN","DOMAIN-SUFFIX"),"Unsupported rule type: "+t)
            need(d not in seen,"Duplicate domain: "+d);seen.add(d)
            need(d not in FORBIDDEN_ROOTS,"Unapproved group root: "+d)
            need(not any(d==x or d.endswith("."+x) for x in FORBIDDEN_TREES),"Excluded domain/tree: "+d)
            need(datetime.date.fromisoformat(row["review_date"]).isoformat()==row["review_date"],"Invalid rule date")
            need(row["review_date"]<=date,"Rule date later than release review date")
            u=urlsplit(row["source_url"])
            need(u.scheme in ("https","http") and u.hostname and not u.username and not u.password
                and not any(c.isspace() for c in row["source_url"]),"Invalid reference URL: "+d)
            need(type(row.get("runtime_app_tested")) is bool,"Missing app test status: "+d)
            need(row["evidence_type"] in ("official_reference","official_page_index","official_entry_observation","official_page_link"),
                "Unknown evidence type: "+d)
    allrows=[r for k in KINDS for r in data[k]]
    for i,row in enumerate(allrows):
        for other in allrows[i+1:]:
            need(not covers(row,other["domain"]) and not covers(other,row["domain"]),
                "Overlapping or redundant domain scopes: "+row["domain"]+" / "+other["domain"])
def render(rows,version,date,kind):
    bank=kind=="bank"
    name="Bank & UnionPay DIRECT" if bank else "Payment DIRECT (Optional)"
    desc=("已复核入口的银行及银联域名优先直连；缓解代理分流异常，非银行 App 全量兼容保证。" if bank
        else "可选：支付平台及所列共享资源域名直连；也会影响其他网站引用的相关资源。")
    replacement=("# Replace the previous bank module with this edition." if bank
        else "# Optional add-on; can be enabled alongside the bank module. Replace only the previous payment add-on.")
    lines=[f"#!name={name}",f"#!desc={desc}","",f"# Version: {version} | Reviewed: {date} | Rules: {len(rows)}",
        "# Self-contained module; no remote rule-set dependency.",replacement,
        "# Rule mode required. DIRECT does not disable MITM or bypass the Surge VPN interface.",
        "# Evidence and coverage limits: README.md and domains.json."]
    if bank:
        entries=detection_entries(rows)
        lines+=["","# Proxy-detection mitigation. These domains are handled by the Surge VIF instead of",
            "# the Surge proxy engine, and resolve to real IPs instead of fake 198.18.x.x answers.",
            "# EFFECT: these hosts appear in the system proxy bypass list instead of being proxied,",
            "# and local DNS probes no longer see a 198.18.x.x fake address.",
            "# COST: MITM, rewrite and ad-block scripts no longer apply to these domains.",
            "# Delete both lines below to return to pure DIRECT routing.",
            "# This does not defeat utun/VPN-interface detection or certificate pinning.",
            "[General]",
            "skip-proxy = %APPEND% "+",".join(entries),
            "always-real-ip = %APPEND% "+",".join(entries)]
    lines+=["","[Rule]"]
    listing=[f"# {name} | {version} | {date} | {len(rows)} rules","# Optional RULE-SET alternative; do not install as a module."]
    previous=None
    for row in rows:
        if row["group"]!=previous:
            previous=row["group"];lines+=["","# "+previous];listing+=["","# "+previous]
        base=row["rule_type"]+","+row["domain"]
        lines+=["# "+row["institution"],base+",DIRECT"];listing+=["# "+row["institution"],base]
    return "\n".join(lines)+"\n","\n".join(listing)+"\n"
def audit_outputs(data):
    upstream=set(json.loads((ROOT/"audit/upstream-domains.json").read_text(encoding="utf-8")))
    now={r["domain"] for k in KINDS for r in data[k]};removed=sorted(upstream-now)
    summary={"version":data["version"],"review_date":data["review_date"],"upstream_rules":len(upstream),
        "bank_rules":len(data["bank"]),"payment_rules":len(data["payment"]),
        "retained_upstream_rules":len(upstream&now),"excluded_or_deferred":len(removed),
        "added":sorted(now-upstream),"native_surge_validated":False,"device_app_tested":False}
    reasons={
        "icbc.com":("out_of_scope","当前首页为 Insurance Corporation of British Columbia，非中国工商银行。"),
        "pingan.com.cn":("narrowed","不整域直连集团业务；仅收官网明确引用的银行业务子域，部分主机为精确匹配。"),
        "ecitic.com":("narrowed","不整域直连；收录官网明确引用的 bank.ecitic.com 与 creditcard.ecitic.com 银行业务子域。"),
        "gzbank.com.cn":("replaced","改收官方入口 gzcb.com.cn；不声称旧域一定无效。"),
        "gzrcb.com":("replaced","改收官方入口 grcbank.com；不声称旧域一定无效。"),
        "eg-bank.com":("unverified","本轮缺少中国恒丰银行业务依据；改收 hfbank.com.cn。"),
        "xccbank.com":("unverified","当前标题为 XCCBank — 统一软件平台，未取得银行业务依据。")}
    b=io.StringIO(newline="");w=csv.writer(b,lineterminator="\n")
    w.writerow(["domain","status","reason","checked_date"])
    for d in removed:
        status,reason=reasons.get(d,("pending_review","本轮官方业务依据不足，暂缓；首页、DNS 或 TLS 失败不等于整域或子域无效。"))
        w.writerow([d,status,reason,data["review_date"]])
    return {"audit/change-summary.json":json.dumps(summary,ensure_ascii=False,indent=2)+"\n",
        "audit/exclusions.csv":b.getvalue()}
def outputs(data):
    result={}
    for kind in KINDS:
        module,listing=render(data[kind],data["version"],data["review_date"],kind)
        sections=re.findall(r"^\[([^\]]+)\]$",module,re.M)
        need(sections==(["General","Rule"] if kind=="bank" else ["Rule"]),"Unexpected module section")
        rule_part=module.split("[Rule]",1)[1]
        active=[x for x in rule_part.splitlines() if x and not x.startswith(("#","["))]
        expected=[r["rule_type"]+","+r["domain"]+",DIRECT" for r in data[kind]]
        need(active==expected,"Rule rendering mismatch")
        need(not any(x in module for x in ("{{{","RULE-SET,","#!system=")),"Unexpected dependency or placeholder")
        if kind=="bank":
            entries=detection_entries(data["bank"])
            general=module.split("[Rule]",1)[0]
            need(all("skip-proxy = %APPEND% "+",".join(entries)==l
                for l in general.splitlines() if l.startswith("skip-proxy")),"skip-proxy mismatch")
            need(all("always-real-ip = %APPEND% "+",".join(entries)==l
                for l in general.splitlines() if l.startswith("always-real-ip")),"always-real-ip mismatch")
            need(len([l for l in general.splitlines() if l.startswith("skip-proxy")])==1,"skip-proxy duplicated")
            need(len([l for l in general.splitlines() if l.startswith("always-real-ip")])==1,"always-real-ip duplicated")
        result[kind+".sgmodule"]=module;result[kind+".list"]=listing
    result.update(audit_outputs(data));return result
def manifest():
    rows=[]
    for name in PACK_FILES:
        path=ROOT/name;need(path.is_file(),"Missing release file: "+name)
        rows.append(hashlib.sha256(path.read_bytes()).hexdigest()+"  "+name)
    return "\n".join(rows)+"\n"
def package(data):
    target=ROOT.parent/("surge-bank-optimized-v"+data["version"]+".zip")
    temp=target.with_suffix(".zip.tmp")
    stamp=datetime.date.fromisoformat(data["review_date"])
    with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as z:
        for name in (*PACK_FILES,"SHA256SUMS"):
            info=zipfile.ZipInfo("surge-bank-optimized/"+name,(stamp.year,stamp.month,stamp.day,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,(ROOT/name).read_bytes())
    with zipfile.ZipFile(temp) as z:need(z.testzip() is None,"Archive integrity failed")
    temp.replace(target);return str(target)
def main():
    p=argparse.ArgumentParser();flags=p.add_mutually_exclusive_group()
    flags.add_argument("--check",action="store_true");flags.add_argument("--package",action="store_true")
    args=p.parse_args();data=json.loads((ROOT/"domains.json").read_text(encoding="utf-8"));validate(data)
    for name,content in outputs(data).items():
        path=ROOT/name
        if args.check:need(path.is_file() and path.read_bytes()==content.encode("utf-8"),"Generated file drifted: "+name)
        else:path.write_bytes(content.encode("utf-8"))
    hashes=manifest();hashpath=ROOT/"SHA256SUMS"
    if args.check:need(hashpath.is_file() and hashpath.read_text(encoding="utf-8")==hashes,"SHA256SUMS is stale")
    else:hashpath.write_bytes(hashes.encode("utf-8"))
    report={"status":"PASS","version":data["version"],"bank_rules":len(data["bank"]),"payment_rules":len(data["payment"]),
        "scope":"Static data, rule rendering, audit metadata and release-file integrity only.",
        "native_surge_validation":False,"device_app_test":False}
    if args.package:report["archive"]=package(data)
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError,OSError) as e:
        print("FAIL:",e,file=sys.stderr);sys.exit(1)
