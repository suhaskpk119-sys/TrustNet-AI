import networkx as nx
from database.models import Incident, IncidentIdentifier


def build_graph_data():
    graph = nx.Graph()
    incidents = Incident.query.order_by(Incident.created_at.desc()).all()
    for incident in incidents:
        graph.add_node(
            f"incident-{incident.id}", kind="incident", label=f"Incident #{incident.id}",
            title=incident.title, timestamp=incident.created_at.isoformat() if incident.created_at else None,
            incident_date=incident.incident_date.isoformat() if incident.incident_date else None,
        )
        for assoc in incident.incident_identifiers:
            ident = assoc.identifier
            node_id = f"identifier-{ident.id}"
            graph.add_node(node_id, kind=ident.identifier_type, label=f"{ident.identifier_type}: {ident.normalized_value}", value=ident.normalized_value)
            graph.add_edge(
                f"incident-{incident.id}", node_id, label=assoc.source_type,
                timestamp=assoc.extracted_at.isoformat() if assoc.extracted_at else None,
            )
    if graph.number_of_nodes():
        positions = nx.spring_layout(graph, seed=21, k=1.2, iterations=80)
        nodes = []
        for node_id, attrs in graph.nodes(data=True):
            x, y = positions[node_id]
            nodes.append({"id": node_id, **attrs, "x": float(x), "y": float(y), "degree": int(graph.degree(node_id))})
        edges = [{"from": a, "to": b, "label": attrs.get("label", "shared indicator"), "timestamp": attrs.get("timestamp")} for a, b, attrs in graph.edges(data=True)]
    else:
        nodes, edges = [], []
    return {"nodes": nodes, "edges": edges, "incident_count": len(incidents), "node_count": len(nodes), "edge_count": len(edges)}
