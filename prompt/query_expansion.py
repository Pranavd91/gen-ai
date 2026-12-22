import html

from common import (
    GeneratedText,
    generate_answer,
    retrieve,
    structured_llm,
)
from langchain_core.prompts import ChatPromptTemplate

expansion_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are a search query expansion specialist.

<instructions>
- Expand the original query using relevant synonyms.
- Add domain-specific keywords and abbreviations.
- Preserve the original meaning, entities and constraints.
- Do not introduce unrelated concepts.
- Do not answer the question.
- Do not invent specific facts or numerical values.
- Return a single expanded search query.
</instructions>
""",
        ),
        (
            "human",
            "<question>{question}</question>",
        ),
    ]
)


expansion_chain = expansion_prompt | structured_llm(GeneratedText)


def query_expansion_rag(question: str):

    # Step 1: Expand the original query
    result = expansion_chain.invoke({"question": html.escape(question)})

    expanded_query = result.text

    print("Original Query:", question)
    print("Expanded Query:", expanded_query)

    # Step 2: Retrieve documents
    retrieved_docs = retrieve(
        expanded_query,
        k=2,
    )

    # Step 3: Generate answer using original question
    return generate_answer(
        question=question,
        retrieved_docs=retrieved_docs,
    )


if __name__ == "__main__":
    question = "How many requests per minute are allowed on a standard plan?"

    response = query_expansion_rag(question)

    print(response.model_dump())
