# PDF GPT - Document Chatbot with FastAPI and GPT-4o

This project is a Document Chatbot powered by FastAPI, which allows users to upload documents (PDF, DOCX, or TXT) and interact with them via a conversational AI model. The AI model uses OpenAI's GPT-4o and sentence embeddings to answer questions based on the content of the uploaded documents.

## Features
- **Document Upload**: Users can upload PDF, DOCX, or TXT documents.
- **Text Extraction**: Extracts text from the uploaded documents (supports PDF, DOCX, TXT).
- **Document Summarization**: Generates a summary of the uploaded document using GPT-4o.
- **Search and Query**: Users can ask questions, and the chatbot will retrieve relevant content from the document and provide answers based on that content.
- **ChromaDB**: The application stores document embeddings in ChromaDB for efficient querying.

## Technologies Used
- **FastAPI**: The web framework used to create the API.
- **PyMuPDF (fitz)**: For text extraction from PDF files.
- **python-docx**: For text extraction from DOCX files.
- **ChromaDB**: A persistent database for document embeddings.
- **SentenceTransformers**: For encoding the document text into embeddings.
- **OpenAI GPT-4o**: For generating document summaries and answering questions.
- **dotenv**: For loading environment variables.

## Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/r2n-talentpro/chat-with-pdf.git
   cd pdf_gpt
   create .env file with OPENAI_API_KEY
   pip install -r requirements.txt
   uvicorn app.main:app --reload
