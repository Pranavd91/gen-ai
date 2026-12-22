import html

from common import (
    GeneratedText,
    embeddings,
    generate_answer,
    structured_llm,
    vector_store,
)
from langchain_core.prompts import ChatPromptTemplate

hyde_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are a hypothetical document generator
for a retrieval augmented generation system.

<instructions>
- Generate a short hypothetical technical document
  that could answer the user's question.
- Write in the style of technical documentation.
- Include relevant domain-specific terminology.
- Preserve entities and constraints from the question.
- Avoid unnecessary invented numerical values.
- Do not generate source citations.
- The generated document is only a retrieval aid,
  not verified evidence.
</instructions>
""",
        ),
        (
            "human",
            "<question>{question}</question>",
        ),
    ]
)


hyde_chain = hyde_prompt | structured_llm(GeneratedText)


def hyde_rag(question: str):

    # Step 1: Generate hypothetical document
    result = hyde_chain.invoke({"question": html.escape(question)})

    hypothetical_document = result.text

    print(
        "Hypothetical Document:",
        hypothetical_document,
    )

    # Step 2: Generate document embedding
    hypothetical_vector = embeddings.embed_documents([hypothetical_document])[0]

    # Step 3: Retrieve actual documents
    retrieved_docs = vector_store.similarity_search_by_vector(
        embedding=hypothetical_vector,
        k=2,
    )

    # Step 4: Generate grounded answer
    return generate_answer(
        question=question,
        retrieved_docs=retrieved_docs,
    )


if __name__ == "__main__":
    question = "How many requests per minute are allowed on a standard plan?"

    response = hyde_rag(question)

    print(response.model_dump())
