from dotenv import load_dotenv

load_dotenv()

import logfire
logfire.configure()
logfire.instrument_pydantic_ai()

from agent import faq_agent, SearchDeps
from ingest import build_index, load_faq_data


def main():
    documents = load_faq_data()
    index = build_index(documents)

    deps = SearchDeps(index=index)

    questions = [
        'How do I run Ollama locally?',
        'I just discovered the course. Can I join it?',
        'What is the deadline for the project?',
    ]

    for question in questions:
        print(f'\nQ: {question}')
        result = faq_agent.run_sync(question, deps=deps)
        print(f'A: {result.output}')


if __name__ == '__main__':
    main()
