
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from agents.orchestrator import (
    identify_required_agents,
    run_sql_tasks
)

from agents.statistics_agent import run_statistics_agent
from agents.visualization_agent import run_visualization_agent
from agents.reporting_agent import generate_report


# ==========================================
# 1. DEFINE SHARED GRAPH STATE
# ==========================================

class AnalystState(TypedDict, total=False):
    question: str
    tasks: dict[str, bool]
    status: str


# ==========================================
# 2. CLASSIFICATION NODE
# ==========================================

def classify_request_node(state: AnalystState):

    question = state.get("question", "").strip()

    print("\n========== LANGGRAPH CLASSIFIER ==========")

    print("Understanding business question:", question)

    tasks = identify_required_agents(question)

    print("\nIdentified tasks:")

    for task, required in tasks.items():
        if required:
            print("Activating:", task)

    if not any(tasks.values()):
        return {
            "tasks": tasks,
            "status": "No matching analytical task identified."
        }

    return {
        "tasks": tasks,
        "status": "Question classified successfully."
    }


# ==========================================
# 3. SQL ANALYST NODE
# ==========================================

def sql_analyst_node(state: AnalystState):

    print("\n========== LANGGRAPH: SQL ANALYST ==========")

    run_sql_tasks(state.get("tasks", {}))

    return {
        "status": "SQL analysis completed."
    }


# ==========================================
# 4. STATISTICAL ANALYST NODE
# ==========================================

def statistics_node(state: AnalystState):

    print("\n========== LANGGRAPH: STATISTICAL ANALYST ==========")

    run_statistics_agent()

    return {
        "status": "Statistical analysis completed."
    }


# ==========================================
# 5. VISUALIZATION NODE
# ==========================================

def visualization_node(state: AnalystState):

    print("\n========== LANGGRAPH: VISUALIZATION ==========")

    run_visualization_agent()

    return {
        "status": "Visualizations generated successfully."
    }


# ==========================================
# 6. REPORTING NODE
# ==========================================

def reporting_node(state: AnalystState):

    print("\n========== LANGGRAPH: REPORTING ==========")

    generate_report()

    return {
        "status": "Business report generated successfully."
    }


# ==========================================
# 7. CONDITIONAL ROUTING FUNCTIONS
# ==========================================

def route_after_classification(state: AnalystState):

    tasks = state.get("tasks", {})

    if not any(tasks.values()):
        return END

    # Complete reports should execute all analytical stages.
    if tasks.get("report"):
        return "sql_analyst"

    sql_required = any(
        tasks.get(key, False)
        for key in ["kpis", "products", "countries", "monthly"]
    )

    if sql_required:
        return "sql_analyst"

    if tasks.get("statistics"):
        return "statistics"

    if tasks.get("visualization"):
        return "visualization"

    return END



def route_after_sql(state: AnalystState):

    tasks = state.get("tasks", {})

    if tasks.get("statistics") or tasks.get("report"):
        return "statistics"

    if tasks.get("visualization"):
        return "visualization"

    return END


def route_after_statistics(state: AnalystState):

    tasks = state.get("tasks", {})

    if tasks.get("visualization") or tasks.get("report"):
        return "visualization"

    return END


def route_after_visualization(state: AnalystState):

    tasks = state.get("tasks", {})

    if tasks.get("report"):
        return "reporting"

    return END


# ==========================================
# 8. BUILD LANGGRAPH WORKFLOW
# ==========================================

builder = StateGraph(AnalystState)


# Register nodes

builder.add_node("classify", classify_request_node)

builder.add_node("sql_analyst", sql_analyst_node)

builder.add_node("statistics", statistics_node)

builder.add_node("visualization", visualization_node)

builder.add_node("reporting", reporting_node)


# Define starting point

builder.add_edge(START, "classify")


# Conditional connections

builder.add_conditional_edges(
    "classify",
    route_after_classification
)

builder.add_conditional_edges(
    "sql_analyst",
    route_after_sql
)

builder.add_conditional_edges(
    "statistics",
    route_after_statistics
)

builder.add_conditional_edges(
    "visualization",
    route_after_visualization
)


# Final node

builder.add_edge("reporting", END)


# Compile workflow

analyst_workflow = builder.compile()


# ==========================================
# 9. RUN WORKFLOW
# ==========================================

def run_workflow(question):

    if not question or not question.strip():
        print("Please enter a business question.")
        return

    initial_state = {
        "question": question.strip()
    }

    print("\n========================================")
    print("       INSIGHTFLOW - LANGGRAPH")
    print("========================================")

    result = analyst_workflow.invoke(initial_state)

    print("\n========== WORKFLOW RESULT ==========")
    print(result.get("status", "Workflow completed."))


if __name__ == "__main__":

    question = input("\nAsk your business question: ")

    run_workflow(question)
