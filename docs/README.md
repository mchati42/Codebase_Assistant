# Codebase Assistant

An AI-powered assistant that helps developers understand large codebases using Retrieval-Augmented Generation (RAG).

## 1. Project Description

Understanding a large codebase can be difficult, especially when a developer joins an existing project with thousands of files.

**Codebase Assistant** allows developers to connect a GitHub repository and ask questions about its source code using natural language.

Examples:

- Where is user authentication implemented?
- How does the payment system work?
- Which files handle user registration?
- Explain how this function works.

The application searches the repository, retrieves relevant code, and uses an LLM to generate answers based on the retrieved information.

Answers will include source files and line numbers to help developers verify the information.

The system should also say when it does not have enough information to answer a question.

## 2. Main Objectives

- Connect GitHub repositories.
- Download and analyze source code.
- Split source files into smaller chunks.
- Index code for efficient searching.
- Search code using BM25 and vector search.
- Generate answers using an LLM.
- Display answers with file paths and line numbers.
- Manage repositories and conversations.

## 3. Technologies

| Component | Technology |
|---|---|
| Frontend | React |
| Backend | Python, FastAPI |
| Main database | PostgreSQL |
| Vector database | Qdrant |
| Keyword search | BM25 |
| AI | LLM |
| Embeddings | Embedding model |
| Background tasks | Celery |
| Task queue | Redis |
| Repository integration | Git, GitHub API |
| Containers | Docker, Docker Compose |
| Testing | Pytest |

## 4. Project Architecture

The application contains the following main components:

### Frontend

React provides the user interface.

Main pages:

- Login
- Dashboard
- Repository management
- Repository details
- AI Chat

### Backend

FastAPI handles HTTP requests and connects the different application components.

Responsibilities:

- Handle API requests.
- Manage users and repositories.
- Communicate with PostgreSQL.
- Communicate with the RAG engine.
- Manage background tasks.

### Database

PostgreSQL stores structured application data:

- Users
- Repositories
- Conversations
- Messages

Qdrant stores code embeddings and supports vector similarity search.

### RAG Engine

The RAG engine understands and searches repository code.

Main operations:

1. Load repository files.
2. Split files into chunks.
3. Generate embeddings.
4. Index code chunks.
5. Retrieve relevant chunks.
6. Generate answers using an LLM.
7. Return answers with their sources.

### Background Processing

Redis and Celery handle long-running tasks, such as downloading and indexing large repositories.

This prevents the user from waiting for the entire indexing process during an HTTP request.

## 5. Project Roadmap

We will build the project step by step.

### Phase 1 — Project Setup

- [ ] Create the project directory.
- [ ] Initialize Git.
- [ ] Initialize the Python backend with `uv`.
- [ ] Install and configure FastAPI.
- [ ] Initialize the React frontend.
- [ ] Configure environment variables.

### Phase 2 — Backend API

- [ ] Understand FastAPI application structure.
- [ ] Create the first API endpoint.
- [ ] Understand HTTP methods.
- [ ] Create repository endpoints.
- [ ] Create chat endpoints.
- [ ] Add error handling.

### Phase 3 — Database

- [ ] Install and configure PostgreSQL.
- [ ] Connect FastAPI to PostgreSQL.
- [ ] Create the users table.
- [ ] Create the repositories table.
- [ ] Create the conversations table.
- [ ] Create the messages table.
- [ ] Define database relationships.

### Phase 4 — Frontend

- [ ] Initialize React.
- [ ] Understand React components.
- [ ] Build the Login page.
- [ ] Build the Dashboard.
- [ ] Build repository management.
- [ ] Build the Chat interface.
- [ ] Connect React to FastAPI.

### Phase 5 — GitHub Integration

- [ ] Accept a GitHub repository URL.
- [ ] Validate the repository URL.
- [ ] Clone the repository.
- [ ] Read repository files.
- [ ] Filter unnecessary files and directories.
- [ ] Prepare source code for indexing.

### Phase 6 — RAG Engine

- [ ] Understand the RAG pipeline.
- [ ] Implement file loading.
- [ ] Implement code chunking.
- [ ] Preserve file paths and line numbers.
- [ ] Generate embeddings.
- [ ] Store embeddings in Qdrant.
- [ ] Implement BM25 search.
- [ ] Implement vector search.
- [ ] Implement hybrid search.
- [ ] Connect the LLM.
- [ ] Generate answers using retrieved code.
- [ ] Return source references.
- [ ] Handle questions without enough evidence.

### Phase 7 — Background Processing

- [ ] Configure Redis.
- [ ] Configure Celery.
- [ ] Create repository indexing tasks.
- [ ] Process large repositories in the background.
- [ ] Track indexing status.

### Phase 8 — Integration and Testing

- [ ] Connect all application components.
- [ ] Test repository registration.
- [ ] Test repository indexing.
- [ ] Test code retrieval.
- [ ] Test AI answers.
- [ ] Test source references.
- [ ] Handle application errors.
- [ ] Write automated tests.

### Phase 9 — Docker and Deployment

- [ ] Create backend Dockerfile.
- [ ] Create frontend Dockerfile.
- [ ] Configure Docker Compose.
- [ ] Run PostgreSQL, Qdrant, Redis, backend, and frontend.
- [ ] Test the complete application.
- [ ] Prepare deployment configuration.

## 6. Project Folder Structure

This is the planned structure. We will create folders gradually as we need them.

```text
codebase-assistant/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   └── dependencies.py
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── security.py
│   │   │
│   │   ├── database/
│   │   │   ├── connection.py
│   │   │   └── models/
│   │   │
│   │   ├── schemas/
│   │   │
│   │   ├── services/
│   │   │   ├── github_service.py
│   │   │   └── repository_service.py
│   │   │
│   │   ├── rag/
│   │   │   ├── loader.py
│   │   │   ├── chunker.py
│   │   │   ├── embeddings.py
│   │   │   ├── retriever.py
│   │   │   └── generator.py
│   │   │
│   │   ├── workers/
│   │   │
│   │   └── main.py
│   │
│   ├── tests/
│   ├── pyproject.toml
│   └── uv.lock
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── types/
│   │   └── App.jsx
│   │
│   └── package.json
│
├── docker/
│
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## 7. Application Workflow

The expected workflow is:

1. The developer opens the application.
2. The developer connects a GitHub repository.
3. FastAPI receives the repository information.
4. The backend starts a repository processing task.
5. The repository is downloaded and its files are read.
6. The RAG engine chunks and indexes the source code.
7. The developer asks a question.
8. The retrieval system searches for relevant code.
9. The LLM generates an answer based on the retrieved code.
10. The frontend displays the answer with file paths and line numbers.

## 8. First Milestone

Our first milestone is to build a working connection between the frontend and backend.

Expected result:

- FastAPI server runs successfully.
- React application runs successfully.
- React sends an HTTP request to FastAPI.
- FastAPI returns a response.
- React displays that response in the browser.

## 9. Development Approach

We will follow these rules throughout development:

- Build one component at a time.
- Understand each technology before using it.
- Keep the code organized.
- Use type hints in Python.
- Write tests for important functionality.
- Use Git commits to track progress.
- Avoid adding unnecessary technologies.
- Test each phase before moving to the next.

**The goal is not just to make the application work. The goal is to understand how to build a complete full-stack RAG application.**