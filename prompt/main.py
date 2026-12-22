from decomposition import decomposition_rag
from hyde import hyde_rag
from multi_query import multi_query_rag
from query_expansion import query_expansion_rag
from query_rewriting import query_rewriting_rag
from step_back import step_back_rag

strategies = {
    "hyde": hyde_rag,
    "expansion": query_expansion_rag,
    "multi_query": multi_query_rag,
    "rewriting": query_rewriting_rag,
    "decomposition": decomposition_rag,
    "step_back": step_back_rag,
}


def execute_rag(
    question: str,
    strategy: str,
    chat_history=None,
):

    if strategy not in strategies:
        raise ValueError(f"Unsupported strategy: {strategy}")

    if strategy == "rewriting":
        return strategies[strategy](
            question=question,
            chat_history=chat_history or [],
        )

    return strategies[strategy](question)


if __name__ == "__main__":
    response = execute_rag(
        question=("Compare standard and premium API rate limits."),
        strategy="hyde",
    )

    print(response.model_dump_json(indent=2))
