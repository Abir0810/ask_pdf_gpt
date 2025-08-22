from fastapi import FastAPI, File, UploadFile, Form, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import os
import shutil
from docx import Document
import chromadb
import openai
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File
import datetime
from app.ai import *
import os

app = FastAPI()



# Load environment variables
load_dotenv()
# Static & Templates
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
templates = Jinja2Templates(directory="templates")

# ChromaDB setup
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(name="documents")


# Load API Key from environment
openai.api_key = os.getenv("OPENAI_API_KEY")

UPLOAD_DIR = "uploads/"
os.makedirs(UPLOAD_DIR, exist_ok=True)

uploaded_files = {}



@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/upload/")
async def upload_file(file: UploadFile = File(...)):
    """Handles file uploads, extracts text, generates a summary, and stores in ChromaDB."""
    try:
        # Ensure upload directory exists
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        
        # Save the uploaded file
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Extract and validate text
        document_text = extract_text(file_path)
        if not document_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Extracted text is empty"
            )

        # Generate summary
        document_summary = generate_summary(document_text)

        # Generate document ID (using filename + content hash)
        doc_id = f"{file.filename}-{hashlib.md5(document_text.encode()).hexdigest()[:8]}"
        
        # Clear existing documents with same filename prefix
        existing_docs = collection.get(where={"filename": file.filename})
        if existing_docs["ids"]:
            collection.delete(ids=existing_docs["ids"])

        # Store in ChromaDB with metadata
        document_embedding = embedding_model.encode(document_text).tolist()
        collection.add(
            ids=[doc_id],
            embeddings=[document_embedding],
            documents=[document_text],
            metadatas=[{
                "filename": file.filename,
                "summary": document_summary,
                "upload_time": datetime.datetime.now().isoformat()
            }]
        )

        # Store in memory cache (optional)
        uploaded_files[doc_id] = {
            "text": document_text,
            "summary": document_summary,
            "filename": file.filename
        }

        return {
            "message": "File uploaded successfully",
            "id": doc_id,
            "filename": file.filename,
            "summary": document_summary,
            "text_length": len(document_text)
        }

    except HTTPException:
        raise
    except Exception as e:
        # Clean up if something went wrong
        if 'file_path' in locals() and os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"File upload failed: {str(e)}"
        )

@app.post("/ask/")
async def ask_question(question: str = Form(...)):
    """Handle document-based questions with proper validation and error handling."""
    try:
        # Validate input question
        if not question or not question.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question cannot be empty"
            )

        # Retrieve relevant context (now returns string)
        relevant_text = retrieve_text(question.strip())
        
        # Check if retrieval failed
        if relevant_text.startswith(("No relevant", "Error retrieving")):
            return {
                "question": question,
                "answer": "Sorry, I couldn't find relevant information in the document to answer your question.",
                "context": None,
                "is_related": False
            }

        # Check question relevance with proper type handling
        is_related = is_question_related(question, str(relevant_text))
        
        if not is_related:
            return {
                "question": question,
                "answer": "Sorry, this question doesn't appear to be related to the document content.",
                "context": None,
                "is_related": False
            }

        # Generate answer with context
        answer = ask_openai(question, relevant_text)
        
        return {
            "question": question,
            "answer": answer,
            "context": relevant_text[:500] + "..." if len(relevant_text) > 500 else relevant_text,
            "is_related": True
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process your question: {str(e)}"
        )
