import pandas as pd

from langchain_ollama import ChatOllama, OllamaEmbeddings
from sklearn.metrics.pairwise import cosine_similarity

df = pd.read_csv("student_marks.csv")

documents = df.astype(str).apply(
    lambda row: " | ".join(
        f"{col}: {row[col]}" for col in df.columns
    ),
    axis=1,
).tolist()

print("Student records loaded:", len(documents))

embeddings_model = OllamaEmbeddings(
    model="nomic-embed-text"
)

document_embeddings = embeddings_model.embed_documents(documents)

print("Embeddings created successfully!")

llm = ChatOllama(
    model="llama3.2",
    temperature=0,
)


def get_attendance_answer(question):
    lowered = question.lower()
    attendance_column = next(
        (column for column in df.columns if "attendance" in column.lower()),
        None,
    )
    if attendance_column is None or "attendance" not in lowered:
        return None

    if "highest" in lowered or "top" in lowered:
        highest = df[attendance_column].max()
        names = df.loc[df[attendance_column] == highest, "Student_Name"].tolist()
        return f"Highest attendance: {', '.join(names)} with {highest:g}%"

    if "lowest" in lowered:
        lowest = df[attendance_column].min()
        names = df.loc[df[attendance_column] == lowest, "Student_Name"].tolist()
        return f"Lowest attendance: {', '.join(names)} with {lowest:g}%"

    if "average" in lowered:
        average = df[attendance_column].mean()
        return f"The average attendance is {average:.2f}%"

    return None


while True:
    question = input("\nYou: ").strip()

    if question.lower() == "exit":
        print("Chatbot: Goodbye!")
        break

    if not question:
        continue

    attendance_answer = get_attendance_answer(question)
    if attendance_answer:
        print("\nChatbot:", attendance_answer)
        continue

    question_embedding = embeddings_model.embed_query(question)

    scores = cosine_similarity(
        [question_embedding],
        document_embeddings,
    )[0]

    top_indices = scores.argsort()[-5:][::-1]

    context = "\n".join(
        documents[i] for i in top_indices
    )

    prompt = f"""
You are a college student performance assistant.

Answer using only the following student records.

Student Records:
{context}

Question:
{question}

Instructions:
- Do not invent marks or student names.
- Give clear and simple answers.
- If the information is unavailable, say so.

Answer:
"""

    response = llm.invoke(prompt)

    print("\nChatbot:", response.content)
