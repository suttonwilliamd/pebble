"""Independent synthetic oracle for exact PB2 tree framing and proposed changes."""
import hashlib,struct,json
import native_resolution as n
def delta(a,b):
    if a is None and b is None:return "unchanged"
    if a is None:return "added"
    if b is None:return "removed"
    m=a["mode"]!=b["mode"];c=(a["length"],a["sha256"])!=(b["length"],b["sha256"]);r=a["manifest"]!=b["manifest"]
    return ("content+mode" if m else "content") if c else ("representation+mode" if m else "representation") if r else "mode" if m else "unchanged"
def candidate(artifact,header=None,entries=None):
    plan=json.loads(artifact)
    if header is None:header,entries=n.facts()
    assert plan["status"]=="complete" and plan["remaining"]==0
    choices={e["path"]:e for e in plan["selections"]};rows=[]
    for e in entries:
        selection=choices.get(e["path"]);chosen=selection["selected"] if selection is not None else e["candidate"]
        origin="choice:"+selection["choice"] if selection is not None else "independent:"+e["decision"]
        rows.append({"path":e["path"],"provenance":origin,"chosen":chosen,"base":e["base"],"left":e["left"],"right":e["right"],"left_delta":delta(e["left"],chosen),"right_delta":delta(e["right"],chosen)})
    active=[e for e in rows if e["chosen"] is not None]
    def edge(e):
        p=e["path"].encode("ascii");s=e["chosen"]
        return struct.pack(">I",len(p))+p+bytes([s["mode"],3])+bytes.fromhex(s["manifest"].split(":")[-1])
    payload=struct.pack(">I",len(active))+b"".join(edge(e) for e in active)
    assert len(payload)<=1048576
    wire=b"PB2\0\x04"+struct.pack(">Q",len(payload))+payload;sha=hashlib.sha256(wire).hexdigest()
    return {"schema":"pebble-studio-browser-candidate-v1","plan_digest":plan["digest_sha256"],"facts_sha256":plan["facts_sha256"],"candidate_tree":"pv2:tree:sha256:"+sha,"wire_sha256":sha,"wire_bytes":len(wire),"paths":len(rows),"leaves":len(active),"left_changed":sum(e["left_delta"]!="unchanged" for e in rows),"right_changed":sum(e["right_delta"]!="unchanged" for e in rows),"entries":rows},wire
def native_preview(artifact,header=None,entries=None):
    if header is None:header,entries=n.facts()
    c,wire=candidate(artifact,header,entries)
    out=["schema\tpebble-studio-candidate-tree-v1","status\tcomplete-preview-only"]
    for k in ("base","left","right"):out.append(k+"\t"+header[k])
    for k in ("base_tree","left_tree","right_tree"):out.append(k.replace("_","-")+"\t"+header[k])
    for k in ("plan_digest","facts_sha256","candidate_tree","wire_sha256","wire_bytes","paths","leaves","left_changed","right_changed"):out.append(k.replace("_","-")+"\t"+str(c[k]))
    def field(e):
        return "-" if e is None else ",".join([e["manifest"],e["kind"],e["length"],e["sha256"]])
    for e in c["entries"]:
        out.append("\t".join(["path",e["path"].encode("ascii").hex(),e["provenance"],field(e["chosen"]),field(e["base"]),field(e["left"]),field(e["right"]),e["left_delta"],e["right_delta"]]))
    return ("\n".join(out)+"\n").encode(),wire
