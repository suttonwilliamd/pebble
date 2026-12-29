"""Exact local fixture recipe + independent native candidate-text wire parser.
No plan upload, arbitrary repo or path input, writes, or generic text parser API.
"""
import hashlib,re
import structured as st,conflict
import native_resolution as n,candidate_oracle as candidate,reconcile_fixture

TEXT_LIMIT=65536
def recipe_plan(base,left,right,recipe,path):
    g=reconcile_fixture.graph();ids=g["ids"]
    st.need(base==ids["base"] and {left,right}=={ids["left"],ids["right"]},"unknown fixture triple")
    reverse=left==ids["right"];h,entries=n.facts(reverse)
    unresolved=[e for e in entries if e["decision"] in ("conflict","namespace-conflict")]
    st.need(isinstance(recipe,str) and len(recipe)==len(unresolved)==7 and re.fullmatch("[blrd]{7}",recipe),"expected exact seven fixture choices")
    st.need(isinstance(path,str) and path in g["dispositions"],"unknown fixture path")
    choices={e["path"]:{"b":"base","l":"left","r":"right","d":"delete"}[k] for e,k in zip(unresolved,recipe)}
    st.need(all(choices[e["path"]]=="delete" or e[choices[e["path"]]] is not None for e in unresolved),"unavailable selected variant")
    raw=n.artifact(choices,reverse);st.need(len(raw)<=8192)
    # Independently reconstruct canonical identities from fixed raw synthetic
    # metadata. Native verifier still has final authority to refuse any recipe.
    c,_=candidate.candidate(raw,h,entries);selected=next(e["chosen"] for e in c["entries"] if e["path"]==path)
    st.need(selected is not None,"candidate absent")
    return raw,c,selected

def parse(raw,base,left,right,path,c,selected):
    rows=st.rows(raw)
    st.need(st.field(rows,"schema")=="pebble-studio-candidate-file-v1")
    for key,value in (("base",base),("left",left),("right",right)):st.need(st.typ(st.field(rows,key),"commit")==value)
    st.need(st.field(rows,"plan-digest")==c["plan_digest"] and st.field(rows,"facts-sha256")==c["facts_sha256"])
    st.need(st.typ(st.field(rows,"candidate-tree"),"tree")==c["candidate_tree"])
    st.need(st.path(st.field(rows,"path-hex"))==path)
    variant=conflict.variant(st.field(rows,"variant"));st.need(variant==selected and variant["mode"]<=1 and int(variant["length"])<=TEXT_LIMIT)
    hx=st.field(rows,"bytes-hex");st.need(len(hx)<=2*TEXT_LIMIT and re.fullmatch("(?:[0-9a-f]{2})*",hx) is not None and not rows)
    data=bytes.fromhex(hx)
    st.need(len(data)==int(variant["length"]) and hashlib.sha256(data).hexdigest()==variant["sha256"],"raw bytes differ")
    try:text=data.decode("utf-8","strict")
    except UnicodeError:raise st.Invalid("binary") from None
    st.need(not any((ord(x)<32 and x not in "\t\r\n") or 127<=ord(x)<=159 for x in text) and not re.search(r"\r(?!\n)",text),"binary or unsupported controls")
    return {"base":base,"left":left,"right":right,"plan_digest":c["plan_digest"],"facts_sha256":c["facts_sha256"],"candidate_tree":c["candidate_tree"],"path":path,"selected":variant,"bytes_hex":hx}
