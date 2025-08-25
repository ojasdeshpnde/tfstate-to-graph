from flask import Flask, render_template, request, redirect, url_for, flash
import json, re

app = Flask(__name__)
app.secret_key = "dev"  # replace in prod

LAST_MERMAID = None


def parse_tfstate(state: dict):
    """Very naive parser: just pull out resources and link on *_id fields if they match other ids."""
    resources = []
    id_index = {}
    for r in state.get("resources", []):
        r_type, r_name = r["type"], r["name"]
        for inst in r.get("instances", []):
            addr = f"{r_type}.{r_name}"
            attrs = inst.get("attributes", {})
            resources.append((addr, f"{r_type}: {r_name}", attrs))
            if "id" in attrs:
                id_index[attrs["id"]] = addr

    edges = []
    for addr, _, attrs in resources:
        for k, v in attrs.items():
            if k.endswith("_id") and v in id_index and id_index[v] != addr:
                edges.append((addr, id_index[v], k))
    return resources, edges


def to_mermaid(resources, edges):
    def safe_id(s):
        return re.sub(r'[^A-Za-z0-9_]', '_', s)

    idmap = {addr: safe_id(addr) for addr, _, _ in resources}
    lines = ["flowchart LR"]
    for addr, label, _ in resources:
        lines.append(f'  {idmap[addr]}["{label}"]')
    for src, dst, reason in edges:
        lines.append(f'  {idmap[src]} -->|{reason}| {idmap[dst]}')
    return "\n".join(lines)


@app.route("/", methods=["GET", "POST"])
def index():
    global LAST_MERMAID
    mermaid_text = LAST_MERMAID
    if request.method == "POST":
        f = request.files.get("file")
        if not f:
            flash("Upload a tfstate JSON file");
            return redirect(url_for("index"))
        try:
            state = json.load(f.stream)
            resources, edges = parse_tfstate(state)
            mermaid_text = to_mermaid(resources, edges)
            LAST_MERMAID = mermaid_text
            flash(f"Parsed {len(resources)} resources, {len(edges)} edges.")
        except Exception as e:
            flash(f"Error: {e}")
    return render_template("index.html", mermaid_text=mermaid_text)


if __name__ == "__main__":
    app.run(debug=True)
