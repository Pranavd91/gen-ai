import html

from common import (
    GeneratedQueries,
    deduplicate,
    generate_answer,
    retrieve,
    structured_llm,
)
from langchain_core.prompts import ChatPromptTemplate

multi_query_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are a multi-query generation specialist.

<instructions>
- Generate {num_queries} distinct search queries
  from the original question.
- Each query must preserve the original intent.
- Use different wording and search perspectives.
- Preserve all important entities and constraints.
- Avoid duplicate queries.
- Do not answer the question.
- Do not introduce unsupported facts.
</instructions>
""",
        ),
        (
            "human",
            "<question>{question}</question>",
        ),
    ]
)


multi_query_chain = multi_query_prompt | structured_llm(GeneratedQueries)


def multi_query_rag(
    question: str,
    num_queries: int = 3,
):

    # Step 1: Generate alternative queries
    result = multi_query_chain.invoke(
        {
            "question": html.escape(question),
            "num_queries": num_queries,
        }
    )

    # Include the original query
    queries = list(dict.fromkeys([question] + result.queries[:num_queries]))

    print("Generated Queries:")

    for query in queries:
        print("-", query)

    # Step 2: Retrieve independently
    all_docs = []

    for query in queries:
        docs = retrieve(query, k=2)

        all_docs.extend(docs)

    # Step 3: Remove duplicate chunks
    unique_docs = deduplicate(all_docs)

    print("Total Retrieved:", len(all_docs))
    print("Unique Documents:", len(unique_docs))

    # Step 4: Generate grounded answer
    return generate_answer(
        question=question,
        retrieved_docs=unique_docs,
    )


if __name__ == "__main__":
    question = "How many requests per minute are allowed on a standard plan?"

    response = multi_query_rag(question)

    print(response.model_dump())
