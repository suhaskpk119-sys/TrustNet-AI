from flask import Blueprint, jsonify, render_template
from modules.relationship_graph import build_graph_data

graph_bp = Blueprint("graph", __name__)


@graph_bp.get("/api/graph")
def graph_page():
    return render_template("graph.html")


@graph_bp.get("/api/graph/data")
def graph_data():
    return jsonify(build_graph_data())
