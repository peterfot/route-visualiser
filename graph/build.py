
def build_graph(rows):
    graph = {
        "nodes": [],
        "edges": []
    }
    nodes = []
    edges = []

    notes = dict()

    #nodes
    for row in rows:
        if row["ip"] is None:
            continue
        if row["ip"] not in notes:
            notes[row["ip"]] = {row["target_ip"]}
        else:
            notes[row["ip"]].add(row["target_ip"])


    for ip, ip_set in notes.items():
        node = {"id": ip, "ip": ip, "weight": len(ip_set)}
        nodes.append(node)
    
    graph["nodes"] = nodes
    
    #edges
    prev_row = None
    for row in rows:
        if prev_row is None: #first row

            prev_row = row
            continue

        if prev_row["run_id"] == row["run_id"] and (prev_row["ip"] and row["ip"]) is not None:
            edge = {"source": prev_row["ip"],
                    "target": row["ip"]}
            if edge not in edges:
                edges.append(edge)
        prev_row = row

    graph["edges"] = edges

    return graph

