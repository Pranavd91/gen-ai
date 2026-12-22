import html

from common import (
    GeneratedQueries,
    deduplicate,
    generate_answer,
    retrieve,
    structured_llm,
)
from langchain_core.prompts import ChatPromptTemplate

decomposition_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are a question decomposition specialist.

<instructions>
- Break a complex question into smaller independent
  and answerable subquestions.
- Generate at most {max_subquestions} subquestions.
- Ensure all parts of the original question are covered.
- Each subquestion must be suitable for document retrieval.
- Preserve important entities and constraints.
- Avoid redundant or overlapping subquestions.
- If the question is simple, return it unchanged
  as a single subquestion.
- Do not answer the questions.
</instructions>
""",
        ),
        (
            "human",
            "<question>{question}</question>",
        ),
    ]
)


decomposition_chain = decomposition_prompt | structured_llm(GeneratedQueries)


def decomposition_rag(
    question: str,
    max_subquestions: int = 5,
):

    # Step 1: Break question into subquestions
    result = decomposition_chain.invoke(
        {
            "question": html.escape(question),
            "max_subquestions": max_subquestions,
        }
    )

    subquestions = result.queries[:max_subquestions] or [question]

    print("Subquestions:")

    for subquestion in subquestions:
        print("-", subquestion)

    # Step 2: Retrieve using original question
    all_docs = retrieve(question, k=2)

    # Step 3: Retrieve for each subquestion
    for subquestion in subquestions:
        retrieved_docs = retrieve(
            subquestion,
            k=2,
        )

        all_docs.extend(retrieved_docs)

    # Step 4: Merge retrieved knowledge
    unique_docs = deduplicate(all_docs)

    # Step 5: Synthesize final answer
    return generate_answer(
        question=question,
        retrieved_docs=unique_docs,
    )


if __name__ == "__main__":
    question = (
        "Compare the rate limits of standard "
        "and premium API plans and explain what "
        "happens when the rate limit is exceeded."
    )

    response = decomposition_rag(question)

    print(response.model_dump())
