from pathlib import Path
import re

import pandas as pd
from langchain_ollama import ChatOllama, OllamaEmbeddings
from sklearn.metrics.pairwise import cosine_similarity


class RagEngine:
    def __init__(self, csv_path: str | Path):
        self.csv_path = Path(csv_path)
        self.documents: list[str] = []
        self.frame: pd.DataFrame | None = None
        self.document_embeddings = None
        self.embeddings_model = None
        self.llm = None

        self._load_data()
        self._initialize_models()

    def _load_data(self) -> None:
        if not self.csv_path.is_file():
            raise FileNotFoundError("The student records file is missing.")

        try:
            frame = pd.read_csv(self.csv_path)
        except Exception as exc:
            raise RuntimeError("The student records could not be read.") from exc

        if frame.empty:
            raise RuntimeError("The student records file is empty.")

        self.frame = frame
        self.documents = frame.astype(str).apply(
            lambda row: " | ".join(f"{column}: {row[column]}" for column in frame.columns),
            axis=1,
        ).tolist()

    def _initialize_models(self) -> None:
        try:
            self.embeddings_model = OllamaEmbeddings(model="nomic-embed-text")
            self.document_embeddings = self.embeddings_model.embed_documents(self.documents)
            self.llm = ChatOllama(model="llama3.2", temperature=0)
        except Exception as exc:
            raise ConnectionError("Ollama could not be reached or a required model is missing.") from exc

    def _numeric_subject_columns(self) -> list[str]:
        if self.frame is None:
            return []

        excluded = {"student_id", "student_name", "attendance_percentage"}
        return [
            column
            for column in self.frame.columns
            if column.lower().replace(" ", "_") not in excluded
            and pd.api.types.is_numeric_dtype(self.frame[column])
        ]

    def _structured_answer(self, question: str) -> str | None:
        if self.frame is None:
            return None

        lowered = question.lower()
        subject_columns = self._numeric_subject_columns()
        subject = next(
            (
                column
                for column in subject_columns
                if column.lower() in lowered
            ),
            None,
        )

        attendance_column = next(
            (
                column
                for column in self.frame.columns
                if "attendance" in column.lower()
            ),
            None,
        )

        if attendance_column and "attendance" in lowered:
            if "highest" in lowered or "top" in lowered:
                highest = self.frame[attendance_column].max()
                names = self.frame.loc[
                    self.frame[attendance_column] == highest,
                    "Student_Name",
                ].tolist()
                return (
                    f"Highest attendance: {', '.join(names)} "
                    f"with {highest:g}%."
                )

            if "lowest" in lowered:
                lowest = self.frame[attendance_column].min()
                names = self.frame.loc[
                    self.frame[attendance_column] == lowest,
                    "Student_Name",
                ].tolist()
                return (
                    f"Lowest attendance: {', '.join(names)} "
                    f"with {lowest:g}%."
                )

            if "average" in lowered:
                average = self.frame[attendance_column].mean()
                return f"The average attendance is {average:.2f}%."

        if "highest" in lowered or "top" in lowered:
            if subject:
                highest = self.frame[subject].max()
                names = self.frame.loc[
                    self.frame[subject] == highest, "Student_Name"
                ].tolist()
                return f"Highest in {subject}: {', '.join(names)} scored {highest:g}."

            if subject_columns:
                average_column = "Overall_Average"
                work = self.frame.copy()
                work[average_column] = work[subject_columns].mean(axis=1)
                highest = work[average_column].max()
                names = work.loc[
                    work[average_column] == highest, "Student_Name"
                ].tolist()
                return (
                    f"Highest overall average: {', '.join(names)} "
                    f"with {highest:.2f}% across {', '.join(subject_columns)}."
                )

        if "average" in lowered:
            if subject:
                average = self.frame[subject].mean()
                return f"The average mark in {subject} is {average:.2f}."

            averages = {
                column: self.frame[column].mean()
                for column in subject_columns
            }
            details = "; ".join(
                f"{column}: {average:.2f}" for column, average in averages.items()
            )
            return f"Average marks by subject: {details}."

        if "above" in lowered:
            threshold = 80

            match = re.search(r"(?:above|over|more than)\s+(\d+(?:\.\d+)?)", lowered)
            if match:
                threshold = float(match.group(1))

            if subject:
                matches = self.frame.loc[
                    self.frame[subject] > threshold,
                    ["Student_Name", subject],
                ]
                names = ", ".join(
                    f"{row.Student_Name} ({getattr(row, subject):g})"
                    for row in matches.itertuples(index=False)
                )
                return names or f"No students scored above {threshold:g} in {subject}."

            if subject_columns:
                matches = self.frame.copy()
                matches["Subjects_Above_Threshold"] = matches[subject_columns].gt(threshold).sum(axis=1)
                matches = matches[matches["Subjects_Above_Threshold"] > 0]
                matches = matches[["Student_Name", "Subjects_Above_Threshold"]]
                names = ", ".join(
                    f"{row.Student_Name} ({row.Subjects_Above_Threshold} subject(s))"
                    for row in matches.itertuples(index=False)
                )
                return names or f"No students scored above {threshold:g}."

        if "improve" in lowered or "weak" in lowered or "lowest" in lowered:
            if subject_columns:
                work = self.frame.copy()
                work["Overall_Average"] = work[subject_columns].mean(axis=1)
                lowest = work.nsmallest(5, "Overall_Average")
                names = ", ".join(
                    f"{row.Student_Name} ({row.Overall_Average:.2f}%)"
                    for row in lowest.itertuples(index=False)
                )
                return f"Students needing academic improvement: {names}."

        return None

    def answer(self, question: str) -> str:
        cleaned_question = question.strip()
        if not cleaned_question:
            raise ValueError("Please enter a question.")

        structured_answer = self._structured_answer(cleaned_question)
        if structured_answer:
            return structured_answer

        try:
            question_embedding = self.embeddings_model.embed_query(cleaned_question)
            scores = cosine_similarity([question_embedding], self.document_embeddings)[0]
            top_indices = scores.argsort()[-5:][::-1]
            context = "\n".join(self.documents[index] for index in top_indices)

            prompt = f"""
You are a college student performance assistant.

Answer using only the following student records.

Student Records:
{context}

Question:
{cleaned_question}

Instructions:
- Do not invent marks or student names.
- Give clear and simple answers.
- If the information is unavailable, say so.

Answer:
"""
            response = self.llm.invoke(prompt)
            answer = getattr(response, "content", str(response)).strip()
            if not answer:
                raise RuntimeError("The model returned an empty response.")
            return answer
        except ValueError:
            raise
        except Exception as exc:
            raise ConnectionError("The chatbot service is temporarily unavailable.") from exc
