
"""
Vocabulary Quest
Author: [Your Name]
Description:
A Python vocabulary learning application using the Gemini API,
Tkinter for the graphical user interface, and SQLite for saving
vocabulary words and quiz results.
"""

import os
import json
import sqlite3
import tkinter as tk
from tkinter import messagebox, scrolledtext
from google import genai


# --------------------------------------------------
# APPLICATION SETTINGS
# --------------------------------------------------

MODEL_NAME = "gemini-3.8-flash"
DATABASE_NAME = "vocabulary_quest.db"

# Get the Gemini API key from the environment variable.
API_KEY = os.getenv("GEMINI_API_KEY")

client = genai.Client(api_key=API_KEY) if API_KEY else None


# --------------------------------------------------
# DATABASE FUNCTIONS
# --------------------------------------------------

def create_database():
    """Create the SQLite database and required tables."""

    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT NOT NULL,
            topic TEXT NOT NULL,
            score INTEGER,
            total_questions INTEGER DEFAULT 5
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vocabulary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            word TEXT,
            translation TEXT,
            example TEXT,
            example_translation TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)

    connection.commit()
    connection.close()


def save_vocabulary(language, topic, words):
    """Save the selected language, topic, and vocabulary in SQLite."""

    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO sessions (language, topic)
        VALUES (?, ?)
    """, (language, topic))

    session_id = cursor.lastrowid

    for item in words:
        cursor.execute("""
            INSERT INTO vocabulary
            (session_id, word, translation, example, example_translation)
            VALUES (?, ?, ?, ?, ?)
        """, (
            session_id,
            item["word"],
            item["translation"],
            item["example"],
            item["example_translation"]
        ))

    connection.commit()
    connection.close()

    return session_id


def save_score(session_id, score, total):
    """Update the database with the user's quiz score."""

    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE sessions
        SET score = ?, total_questions = ?
        WHERE id = ?
    """, (score, total, session_id))

    connection.commit()
    connection.close()


def review_saved_results():
    """Retrieve previously saved vocabulary and quiz results."""

    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, language, topic, score, total_questions
        FROM sessions
        ORDER BY id DESC
    """)

    sessions = cursor.fetchall()

    results = []

    for session in sessions:
        session_id, language, topic, score, total = session

        cursor.execute("""
            SELECT word, translation, example, example_translation
            FROM vocabulary
            WHERE session_id = ?
        """, (session_id,))

        words = cursor.fetchall()

        results.append({
            "language": language,
            "topic": topic,
            "score": score,
            "total": total,
            "words": words
        })

    connection.close()

    return results


# --------------------------------------------------
# GEMINI API FUNCTIONS
# --------------------------------------------------

def call_gemini(prompt):
    """Send a prompt to Gemini and return its response."""

    if client is None:
        raise ValueError(
            "Gemini API key not found. Set the GEMINI_API_KEY environment variable."
        )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config={
            "response_mime_type": "application/json"
        }
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    return response.text


def generate_vocabulary(language, topic):
    """Ask Gemini to generate 10 vocabulary words and examples."""

    prompt = f"""
    You are a language learning teacher.

    Generate exactly 10 useful vocabulary words in {language}
    related to the topic of {topic}.

    Return ONLY valid JSON using this format:

    {{
        "words": [
            {{
                "word": "Spanish word",
                "translation": "English translation",
                "example": "A sentence in Spanish",
                "example_translation": "English translation of the sentence"
            }}
        ]
    }}

    Requirements:
    - Generate exactly 10 words.
    - Include accurate English translations.
    - Include one natural example sentence for each word.
    - Translate each example sentence into English.
    - Do not include markdown or additional text.
    """

    response_text = call_gemini(prompt)
    data = json.loads(response_text)

    words = data["words"]

    if len(words) != 10:
        raise ValueError("Gemini did not generate exactly 10 words.")

    required_fields = [
        "word",
        "translation",
        "example",
        "example_translation"
    ]

    for item in words:
        if not all(item.get(field) for field in required_fields):
            raise ValueError("A vocabulary entry is missing information.")

    return words


def generate_quiz(words):
    """Ask Gemini to generate five multiple-choice quiz questions."""

    vocabulary_list = json.dumps(words, ensure_ascii=False)

    prompt = f"""
    You are a language teacher creating a vocabulary quiz.

    Use ONLY the following vocabulary list:

    {vocabulary_list}

    Create exactly 5 multiple-choice questions.

    Return ONLY valid JSON using this format:

    {{
        "questions": [
            {{
                "question": "What does the word hola mean?",
                "options": [
                    "Hello",
                    "Goodbye",
                    "Thank you",
                    "Please"
                ],
                "answer_index": 0
            }}
        ]
    }}

    Requirements:
    - Create exactly 5 questions.
    - Each question must have exactly 4 answer choices.
    - Each answer_index must be an integer from 0 to 3.
    - The answer_index identifies the correct choice.
    - Questions must test the provided vocabulary.
    - Make sure there is only one correct answer per question.
    - Do not include markdown or additional text.
    """

    response_text = call_gemini(prompt)
    data = json.loads(response_text)

    questions = data["questions"]

    if len(questions) < 5:
        raise ValueError("Gemini must generate at least 5 questions.")

    for question in questions:
        if len(question["options"]) != 4:
            raise ValueError("Each question must have four choices.")

        answer = question["answer_index"]

        if not isinstance(answer, int) or not 0 <= answer < 4:
            raise ValueError("A quiz answer is invalid.")

    return questions[:5]


# --------------------------------------------------
# MAIN TKINTER APPLICATION
# --------------------------------------------------

class VocabularyQuest:
    """Create and manage the Vocabulary Quest graphical application."""

    def __init__(self):
        """Set up the main window and its graphical components."""

        self.window = tk.Tk()
        self.window.title("Vocabulary Quest")
        self.window.geometry("850x700")

        self.words = []
        self.session_id = None
        self.language = ""
        self.topic = ""

        # Application heading
        tk.Label(
            self.window,
            text="VOCABULARY QUEST",
            font=("Arial", 22, "bold")
        ).pack(pady=15)

        tk.Label(
            self.window,
            text="Learn new words and test your knowledge!",
            font=("Arial", 12)
        ).pack(pady=5)

        # Language input
        tk.Label(
            self.window,
            text="Enter a language (Spanish, French, Portuguese, etc.):",
            font=("Arial", 11)
        ).pack(pady=5)

        self.language_entry = tk.Entry(
            self.window,
            width=40,
            font=("Arial", 11)
        )
        self.language_entry.pack(pady=5)

        # Topic input
        tk.Label(
            self.window,
            text="Enter a topic (Food, Travel, School, etc.):",
            font=("Arial", 11)
        ).pack(pady=5)

        self.topic_entry = tk.Entry(
            self.window,
            width=40,
            font=("Arial", 11)
        )
        self.topic_entry.pack(pady=5)

        # Buttons
        tk.Button(
            self.window,
            text="GENERATE VOCABULARY",
            width=25,
            command=self.handle_generate
        ).pack(pady=8)

        tk.Button(
            self.window,
            text="TAKE QUIZ",
            width=25,
            command=self.handle_quiz
        ).pack(pady=8)

        tk.Button(
            self.window,
            text="REVIEW SAVED RESULTS",
            width=25,
            command=self.handle_review
        ).pack(pady=8)

        # Output area
        tk.Label(
            self.window,
            text="Vocabulary and Results:",
            font=("Arial", 12, "bold")
        ).pack(pady=8)

        self.output = scrolledtext.ScrolledText(
            self.window,
            width=95,
            height=22,
            wrap=tk.WORD,
            font=("Arial", 10)
        )
        self.output.pack(padx=15, pady=10, fill=tk.BOTH, expand=True)

        self.window.mainloop()

    def display_text(self, text):
        """Display text in the main application output area."""

        self.output.delete("1.0", tk.END)
        self.output.insert(tk.END, text)

    def handle_generate(self):
        """Get user input and generate vocabulary using Gemini."""

        language = self.language_entry.get().strip()
        topic = self.topic_entry.get().strip()

        if not language or not topic:
            messagebox.showwarning(
                "Missing Information",
                "Please enter both a language and a topic."
            )
            return

        self.display_text("Generating vocabulary... Please wait.")
        self.window.update_idletasks()

        try:
            self.words = generate_vocabulary(language, topic)

            self.language = language
            self.topic = topic

            # Save vocabulary in SQLite.
            self.session_id = save_vocabulary(
                language,
                topic,
                self.words
            )

            output_text = (
                f"LANGUAGE: {language}\n"
                f"TOPIC: {topic}\n"
                f"VOCABULARY WORDS\n"
                f"{'=' * 65}\n\n"
            )

            for number, item in enumerate(self.words, start=1):
                output_text += (
                    f"{number}. {item['word']}\n"
                    f"   English: {item['translation']}\n"
                    f"   Example: {item['example']}\n"
                    f"   Translation: {item['example_translation']}\n\n"
                )

            output_text += (
                "\nYou have completed Part 1!\n"
                "Review your words and click TAKE QUIZ when ready."
            )

            self.display_text(output_text)

            messagebox.showinfo(
                "Vocabulary Complete",
                "Your 10 vocabulary words have been generated and saved!"
            )

        except Exception as error:
            self.display_text("An error occurred:\n" + str(error))
            messagebox.showerror("Error", str(error))

    def handle_quiz(self):
        """Generate a quiz and open the quiz window."""

        if not self.words or self.session_id is None:
            messagebox.showwarning(
                "No Vocabulary",
                "Please generate vocabulary before taking the quiz."
            )
            return

        self.display_text("Generating your quiz... Please wait.")
        self.window.update_idletasks()

        try:
            questions = generate_quiz(self.words)
            self.show_quiz(questions)

        except Exception as error:
            self.display_text("An error occurred:\n" + str(error))
            messagebox.showerror("Quiz Error", str(error))

    def show_quiz(self, questions):
        """Display multiple-choice questions in a separate window."""

        quiz_window = tk.Toplevel(self.window)
        quiz_window.title("Vocabulary Quest Quiz")
        quiz_window.geometry("750x650")

        tk.Label(
            quiz_window,
            text="VOCABULARY QUIZ",
            font=("Arial", 18, "bold")
        ).pack(pady=10)

        tk.Label(
            quiz_window,
            text="Select the correct answer for each question.",
            font=("Arial", 11)
        ).pack(pady=5)

        # Store each question's selected answer.
        answers = []

        # Make the quiz scrollable.
        canvas = tk.Canvas(quiz_window)
        scrollbar = tk.Scrollbar(
            quiz_window,
            orient="vertical",
            command=canvas.yview
        )

        quiz_frame = tk.Frame(canvas)

        quiz_frame.bind(
            "<Configure>",
            lambda event: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )

        canvas.create_window(
            (0, 0),
            window=quiz_frame,
            anchor="nw"
        )

        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        for number, question in enumerate(questions, start=1):

            question_frame = tk.LabelFrame(
                quiz_frame,
                text=f"Question {number}",
                padx=10,
                pady=10
            )
            question_frame.pack(
                fill=tk.X,
                padx=15,
                pady=10
            )

            tk.Label(
                question_frame,
                text=question["question"],
                font=("Arial", 11, "bold"),
                wraplength=650,
                justify=tk.LEFT
            ).pack(anchor="w", pady=5)

            selected_answer = tk.IntVar(value=-1)
            answers.append(selected_answer)

            for index, option in enumerate(question["options"]):

                tk.Radiobutton(
                    question_frame,
                    text=option,
                    variable=selected_answer,
                    value=index,
                    wraplength=600,
                    justify=tk.LEFT
                ).pack(anchor="w")

        def submit_quiz():
            """Calculate the quiz score and display correct answers."""

            if any(answer.get() == -1 for answer in answers):
                messagebox.showwarning(
                    "Incomplete Quiz",
                    "Please answer all questions before submitting."
                )
                return

            score = 0
            review_text = "QUIZ RESULTS\n"
            review_text += "=" * 45 + "\n\n"

            for number, question in enumerate(questions, start=1):

                user_answer = answers[number - 1].get()
                correct_answer = question["answer_index"]

                if user_answer == correct_answer:
                    score += 1
                    result = "Correct!"
                else:
                    result = "Incorrect."

                correct_text = question["options"][correct_answer]
                chosen_text = question["options"][user_answer]

                review_text += (
                    f"Question {number}: {result}\n"
                    f"Your answer: {chosen_text}\n"
                    f"Correct answer: {correct_text}\n\n"
                )

            # Save the final score in SQLite.
            save_score(
                self.session_id,
                score,
                len(questions)
            )

            review_text += (
                f"FINAL SCORE: {score}/{len(questions)}\n"
                f"PERCENTAGE: {score / len(questions) * 100:.0f}%\n"
            )

            self.display_text(review_text)

            messagebox.showinfo(
                "Quiz Completed",
                f"You scored {score} out of {len(questions)}!"
            )

            quiz_window.destroy()

        tk.Button(
            quiz_window,
            text="SUBMIT QUIZ",
            command=submit_quiz,
            width=20
        ).pack(pady=12)

    def handle_review(self):
        """Display previously saved vocabulary and quiz results."""

        results = review_saved_results()

        if not results:
            messagebox.showinfo(
                "No Saved Results",
                "There are no saved vocabulary sessions yet."
            )
            return

        output_text = "SAVED VOCABULARY AND QUIZ RESULTS\n"
        output_text += "=" * 65 + "\n\n"

        for number, session in enumerate(results, start=1):

            output_text += (
                f"SESSION {number}\n"
                f"Language: {session['language']}\n"
                f"Topic: {session['topic']}\n"
            )

            if session["score"] is None:
                output_text += "Quiz: Not completed yet\n"
            else:
                output_text += (
                    f"Quiz Score: {session['score']}/"
                    f"{session['total']}\n"
                )

            output_text += "\nVOCABULARY:\n"

            for word in session["words"]:
                output_text += (
                    f"- {word[0]} = {word[1]}\n"
                    f"  Example: {word[2]}\n"
                    f"  Translation: {word[3]}\n"
                )

            output_text += "\n" + "-" * 65 + "\n\n"

        self.display_text(output_text)


# --------------------------------------------------
# MAIN PROGRAM
# --------------------------------------------------

def main():
    """Start the application and create the database."""

    create_database()

    VocabularyQuest()


if __name__ == "__main__":
    main()
