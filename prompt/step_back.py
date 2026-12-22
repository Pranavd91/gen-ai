import html

from common import (
    GeneratedText,
    deduplicate,
    generate_answer,
    retrieve,
    structured_llm,
)
from langchain_core.prompts import ChatPromptTemplate

step_back_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are a step-back question generation specialist.

<instructions>
- Identify the fundamental concept behind
  the original question.
- Generate a broader and more general question.
- The broader question should help retrieve
  relevant background knowledge or principles.
- Preserve relevance to the original question.
- Do not make the question unnecessarily broad.
- Do not answer the question.
</instructions>
""",
        ),
        (
            "human",
            """
<examples>

<input>
Why does the API return HTTP 429 after 60 requests?
</input>

<output>
How do API rate-limiting policies work?
</output>

<input>
Why does vector search return irrelevant chunks?
</input>

<output>
What factors affect semantic retrieval relevance?
</output>

</examples>

<question>
{question}
</question>
""",
        ),
    ]
)


step_back_chain = step_back_prompt | structured_llm(GeneratedText)


def step_back_rag(question: str):

    # Step 1: Generate broader question
    result = step_back_chain.invoke({"question": html.escape(question)})
    print("Step-Back Question Generation Result:", result.text)
    step_back_question = result.text

    print("Original Question:", question)
    print("Step-Back Question:", step_back_question)

    # Step 2: Retrieve specific information
    specific_docs = retrieve(
        question,
        k=2,
    )

    # Step 3: Retrieve background information
    general_docs = retrieve(
        step_back_question,
        k=2,
    )

    # Step 4: Merge and deduplicate
    combined_docs = deduplicate(specific_docs + general_docs)

    # Step 5: Answer the original question
    return generate_answer(
        question=question,
        retrieved_docs=combined_docs,
    )


if __name__ == "__main__":
    question = (
        "Why does the API return HTTP 429 "
        "when I exceed 60 requests per minute "
        "on the standard plan?"
    )

    response = step_back_rag(question)

    print(response.model_dump())
