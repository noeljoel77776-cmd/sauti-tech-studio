#!/usr/bin/env python3
"""Command line for Sauti Tech Studio (used by the Claude Code agent `sauti-tech`).
  sauti.py scout                 find trending topics
  sauti.py topics                list topics
  sauti.py make <topic_id>       create content for a topic
  sauti.py make-custom "title"   create content about anything
  sauti.py content               list content + status
  sauti.py show <content_id>     full plan, caption, files
  sauti.py publish <content_id>  post to Instagram/TikTok
  sauti.py dms                   recent auto DMs
  sauti.py status                overview
  sauti.py pause | resume        autopilot kill switch
  sauti.py brands                list brands (use --brand N on any command; default 1)
  sauti.py approve <content_id>  schedule a post in review/held
  sauti.py revise <id> "feedback" rewrite a post with your notes"""
import json, sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from app import db, pipeline
from app.agents import scout, growth

db.init()
a = sys.argv[1:] or ["status"]
BRAND = 1
if "--brand" in a:
    i = a.index("--brand"); BRAND = int(a[i + 1]); del a[i:i + 2]
cmd = a[0]
if cmd == "scout":
    print("\n".join(scout.run(BRAND)) or "no new topics")
elif cmd == "topics":
    for t in db.q("SELECT id,score,status,title,summary FROM topics WHERE brand_id=? ORDER BY status='new' DESC, score DESC LIMIT 25", (BRAND,)):
        print(f"#{t['id']:<4} {t['score']:>3.0f}  {t['status']:<8} {t['title']}\n       {t['summary'] or ''}")
elif cmd == "make":
    cid = pipeline.produce(int(a[1])); c = db.q("SELECT status,error FROM content WHERE id=?", (cid,), one=True)
    print(f"content #{cid}: {c['status']} {c['error'] or ''}")
elif cmd == "make-custom":
    tid = db.ex("INSERT INTO topics(brand_id,title,url,source,score,summary,status,created) VALUES(?,?,?,?,?,?,?,?)",
                (BRAND, a[1], f"custom:{time.time()}", "You", 100, a[2] if len(a) > 2 else "", "new", time.time()))
    cid = pipeline.produce(tid); c = db.q("SELECT status,error FROM content WHERE id=?", (cid,), one=True)
    print(f"content #{cid}: {c['status']} {c['error'] or ''}")
elif cmd == "content":
    for c in db.q("SELECT c.id,c.status,c.keyword,c.error,c.scheduled,t.title FROM content c JOIN topics t ON t.id=c.topic_id WHERE c.brand_id=? ORDER BY c.id DESC LIMIT 20", (BRAND,)):
        when = time.strftime(" @%a %H:%M", time.localtime(c["scheduled"])) if c["scheduled"] and c["status"] == "scheduled" else ""
        print(f"#{c['id']:<4} {c['status']:<10}{when} {c['keyword'] or '':<8} {c['title']}  {c['error'] or ''}")
elif cmd == "show":
    c = db.q("SELECT * FROM content WHERE id=?", (int(a[1]),), one=True)
    print(json.dumps({k: (json.loads(v) if k in ("plan", "carousel") and v else v) for k, v in c.items() if k != "research"},
                     ensure_ascii=False, indent=2))
elif cmd == "publish":
    print(pipeline.publish(int(a[1])))
elif cmd == "brands":
    for b in db.q("SELECT * FROM brands"):
        acc = {x["platform"]: f"{x['mode']}:{x['username']}" for x in db.q("SELECT * FROM accounts WHERE brand_id=?", (b["id"],))}
        print(f"#{b['id']} {b['name']} {b['handle']} niche={b['niche']} approval={b['approval']} accounts={acc}")
elif cmd == "approve":
    from app.main import approve; approve(int(a[1])); time.sleep(1)
    print(db.q("SELECT status, scheduled FROM content WHERE id=?", (int(a[1]),), one=True))
elif cmd == "revise":
    pipeline.revise(int(a[1]), a[2]); print(db.q("SELECT status,error FROM content WHERE id=?", (int(a[1]),), one=True))
elif cmd == "dms":
    for d in db.q("SELECT * FROM dms WHERE brand_id=? AND status!='no-match' ORDER BY id DESC LIMIT 20", (BRAND,)):
        print(f"@{d['username']}: {d['text']}  -> {d['keyword']} [{d['status']}]")
elif cmd in ("pause", "resume"):
    db.kv_set("paused", cmd == "pause"); print(cmd + "d")
else:
    from app.main import overview
    print(json.dumps(overview(BRAND), indent=2))
